// Linux launcher. Only the short-lived search child needs Python.
use std::{
    env, fs::{self, File}, io::{self, Read, Write, BufRead, BufReader},
    net::{TcpListener, TcpStream}, os::{fd::OwnedFd, unix::net::UnixStream},
    path::{Path, PathBuf}, process::{Child, Command, Stdio},
    sync::mpsc::{self, SyncSender, RecvTimeoutError}, thread, time::Duration,
};

fn trace_search() -> bool {
    env::var("ELUTORIUM_SEARCH_TIMING").as_deref() == Ok("1")
}

// Read on demand. No persistent monitor, polling thread or disk cache.
fn available_mib() -> Option<u64> {
    let text = fs::read_to_string("/proc/meminfo").ok()?;
    let kib = text.lines().find_map(|s| s.strip_prefix("MemAvailable:"))?
        .split_whitespace().next()?.parse::<u64>().ok()?;
    let read = |file: &str| fs::read_to_string(file).ok()?.trim().parse::<u64>().ok();
    let mut mib = kib / 1024;
    if let (Some(limit),Some(used)) = (read("/sys/fs/cgroup/memory.max"),read("/sys/fs/cgroup/memory.current")) {
        mib = mib.min(limit.saturating_sub(used) / 1048576);
    }
    Some(mib)
}

fn tab_delay(mib: Option<u64>) -> u16 {
    match mib {
        Some(0..=511) => 15,
        Some(512..=1023) => 45,
        Some(1024..=2048) => 120,
        _ => 300,
    }
}

#[test]
fn tab_delay_boundaries() {
    for (mib, delay) in [(0,15),(511,15),(512,45),(1023,45),(1024,120),(2048,120),(2049,300)] {
        assert_eq!(tab_delay(Some(mib)),delay);
    }
    assert_eq!(tab_delay(None),300);
}

fn normal_idle(previous: &mut Option<std::time::Instant>, now: std::time::Instant) -> Duration {
    let repeated = previous.replace(now).is_some_and(|last| now.duration_since(last) < Duration::from_secs(30));
    Duration::from_secs(if repeated {20} else {5})
}
const LIMIT: usize = 8192;
// Epoch zero belongs to ordinary browsing. Closing Veil interrupts even a
// blocked worker read. An older close cannot interrupt a newer window group.
static PRIVATE_SOCKET: std::sync::Mutex<Option<(u64, UnixStream)>> = std::sync::Mutex::new(None);
static RUNNING: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
static CLOSED: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
use std::sync::atomic::Ordering::SeqCst;
// Scoped to one HTTP request. A closed tab cannot cancel another tab's search.
#[derive(Default)]
struct Ticket {
    canceled: std::sync::atomic::AtomicBool,
    active: std::sync::Mutex<Option<UnixStream>>,
}
impl Ticket {
    fn cancel(&self) {
        self.canceled.store(true, SeqCst);
        if let Some(socket) = self.active.lock().unwrap().take() {
            let _ = socket.shutdown(std::net::Shutdown::Both);
        }
    }
}

struct Scratch(PathBuf);
impl Scratch {
    fn create(private: bool) -> io::Result<Self> {
        static NEXT: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
        let base = if private || Path::new("/dev/shm").is_dir() {
            PathBuf::from("/dev/shm")
        } else { env::temp_dir() };
        for _ in 0..64 {
            let path=base.join(format!("elutorium-{}-{}",std::process::id(),NEXT.fetch_add(1,SeqCst)));
            match fs::create_dir(&path) {
                Ok(()) => return Ok(Self(path)),
                Err(e) if e.kind()==io::ErrorKind::AlreadyExists => continue,
                Err(e) => return Err(e),
            }
        }
        Err(io::Error::other("No free search directory"))
    }
}
impl Drop for Scratch {
    fn drop(&mut self) { let _ = fs::remove_dir_all(&self.0); }
}

enum Job {
    Close(u64),
    Warm,
    Cool(u64),
    Query { text: String, epoch: u64, ticket: std::sync::Arc<Ticket>, reply: SyncSender<String> },
}
struct Worker { child: Child, socket: UnixStream, scratch: Option<Scratch>, epoch: u64 }

impl Worker {
    fn start(dir: &Path, epoch: u64) -> io::Result<Self> {
        let start = std::time::Instant::now();
        let (socket, other) = UnixStream::pair()?;
        socket.set_read_timeout(Some(Duration::from_secs(30)))?;
        socket.set_write_timeout(Some(Duration::from_secs(3)))?;
        let mut cmd = Command::new(dir.join("runtime/bin/python3.12"));
        if let Some(tmp) = env::var_os("XDG_RUNTIME_DIR") {
            cmd.env("TMPDIR", tmp);
        } else if Path::new("/dev/shm").is_dir() {
            cmd.env("TMPDIR", "/dev/shm");
        }
        let scratch=Scratch::create(epoch!=0).map(Some).or_else(|e| if epoch==0 {Ok(None)} else {Err(e)})?;
        if let Some(dir)=&scratch {cmd.env("ELUTORIUM_SCRATCH",&dir.0);}
        else {cmd.env_remove("ELUTORIUM_SCRATCH");}
        if available_mib().is_some_and(|m| m<512) {cmd.env("ELUTORIUM_LIGHT","1");}
        // -I ignores PYTHONMALLOC. Keep isolated import paths in the opt-in allocator trial.
        if env::var("ELUTORIUM_PYTHON_MALLOC").as_deref()==Ok("1") {
            for (key,_) in env::vars_os() {
                if key.to_string_lossy().starts_with("PYTHON") { cmd.env_remove(key); }
            }
            cmd.env("PYTHONMALLOC","malloc").arg("-sSBP");
        } else { cmd.arg("-ISB"); }
        cmd.arg(dir.join("tools/worker.py"));
        if epoch != 0 {
            cmd.arg("--private").stdout(Stdio::null()).stderr(Stdio::null());
        }
        let mut active = if epoch!=0 {Some(PRIVATE_SOCKET.lock().unwrap())} else {None};
        if epoch!=0 && epoch<=CLOSED.load(SeqCst) {return Err(io::Error::other("Closed private session"));}
        let control=if epoch!=0 {Some(socket.try_clone()?)}else{None};
        let child = cmd
            .stdin(Stdio::from(OwnedFd::from(other))).spawn()?;
        if let Some(slot)=active.as_mut() { **slot=Some((epoch,control.unwrap())); }
        drop(active);
        RUNNING.store(true,SeqCst);
        let mut worker = Self { child, socket, scratch, epoch };
        let mut ready = [0];
        worker.socket.read_exact(&mut ready)?;
        if ready != *b"R" { return Err(io::Error::other("Search initialization failed")); }
        if epoch == 0 && trace_search() {
            eprintln!("Elutorium worker startup {} ms", start.elapsed().as_millis());
        }
        Ok(worker)
    }

    fn query(&mut self, q: &str) -> io::Result<String> {
        self.socket.write_all(&(q.len() as u32).to_be_bytes())?;
        self.socket.write_all(q.as_bytes())?;
        let mut header = [0; 4];
        self.socket.read_exact(&mut header)?;
        let size = u32::from_be_bytes(header) as usize;
        if size > 4_194_304 { return Err(io::Error::other("Oversized response")); }
        let mut data = vec![0; size];
        self.socket.read_exact(&mut data)?;
        String::from_utf8(data).map_err(io::Error::other)
    }
}
impl Drop for Worker {
    fn drop(&mut self) {

        let _ = self.socket.shutdown(std::net::Shutdown::Both);
        for _ in 0..20 {
            if let Ok(Some(_)) = self.child.try_wait() { break; }
            thread::sleep(Duration::from_millis(25));
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
        drop(self.scratch.take());
        RUNNING.store(false,SeqCst);
        if self.epoch!=0 { PRIVATE_SOCKET.lock().unwrap().take(); }
    }
}

fn search(dir: PathBuf, rx: mpsc::Receiver<Job>) {
    let mut worker: Option<Worker> = None;
    let mut previous = None;
    let mut epoch = 0;
    let mut expires = std::time::Instant::now();
    loop {
        if worker.is_some() && (expires <= std::time::Instant::now() ||
            (epoch != 0 && epoch <= CLOSED.load(SeqCst))) { worker = None; }
        let job = if worker.is_some() {
            match rx.recv_timeout(expires.saturating_duration_since(std::time::Instant::now())) {
                Ok(job) => job,
                Err(RecvTimeoutError::Timeout) => { worker = None; continue; }
                Err(_) => break,
            }
        } else if let Ok(job) = rx.recv() { job } else { break };
        match job {
            Job::Close(id) => {
                if epoch == id { worker = None; }
            }
            Job::Cool(id) => {
                if epoch == id { drop(worker.take()); previous = None; }
            }
            Job::Warm => {
                if available_mib().is_some_and(|m| m < 512) { continue; }
                if worker.is_none() {
                    epoch = 0;
                    worker = Worker::start(&dir, 0).ok();
                    expires = std::time::Instant::now();
                }
                // Keep a typing session warm without shortening a search timeout.
                if epoch == 0 {
                    expires = expires.max(std::time::Instant::now() + Duration::from_secs(8));
                }
            }
            Job::Query {text, epoch:id, ticket, reply} => {
                if ticket.canceled.load(SeqCst) { continue; }
                if id != 0 && id <= CLOSED.load(SeqCst) { continue; }
                if epoch != id { drop(worker.take()); epoch = id; }
                if worker.is_none() { worker = Worker::start(&dir, id).ok(); }
                let started = std::time::Instant::now();
                {
                    let mut active=ticket.active.lock().unwrap();
                    if ticket.canceled.load(SeqCst) { continue; }
                    *active=worker.as_ref().and_then(|w| w.socket.try_clone().ok());
                }
                let result = worker.as_mut().and_then(|w| w.query(&text).ok());
                ticket.active.lock().unwrap().take();
                if id == 0 && trace_search() {
                    eprintln!("Elutorium worker query {} ms", started.elapsed().as_millis());
                }
                if let Some(body) = result {
                    expires = std::time::Instant::now() +
                        match (id,available_mib()) {
                            (0,Some(0..=511)) => Duration::from_secs(3),
                            (0,Some(512..=1023)) => Duration::from_secs(5),
                            (0,_) => normal_idle(&mut previous, std::time::Instant::now()),
                            _ => Duration::from_secs(10),
                        };
                    let _ = reply.send(body);
                } else { worker = None; }
            }
        }
    }
}


fn decode(s: &str) -> Option<String> {
    let mut bytes = s.bytes();
    let mut result = Vec::with_capacity(s.len());
    while let Some(c) = bytes.next() {
        result.push(match c {
            b'+' => b' ',
            b'%' => ((bytes.next()? as char).to_digit(16)? * 16
                + (bytes.next()? as char).to_digit(16)?) as u8,
            _ => c
        });
    }
    String::from_utf8(result).ok()
}

fn looks_like_address(q: &str) -> bool {
    let first = q.split_whitespace().next().unwrap_or("");
    // A dotted product name followed by ordinary words is usually a query.
    // Keep ports, paths, credentials, IPs and query parameters local.
    if first.len() < q.len() && first.contains('.') && first.chars().any(char::is_alphabetic)
        && !first.to_ascii_lowercase().ends_with(".local")
        && !first.to_ascii_lowercase().ends_with(".localhost")
        && q.chars().all(|c| c.is_alphanumeric() || c.is_whitespace() || ".-_".contains(c))
    {
        return false;
    }
    first.eq_ignore_ascii_case("localhost") || first.contains(['.', ':', '/', '@', '[', ']', '\\', '。', '．', '｡', '?', '#'])
        || q.contains("://")
}

fn address(q: &str) -> Option<String> {
    if !looks_like_address(q) || q.contains('\\') || q.chars().any(char::is_control) { return None; }
    let base = match q.split_once("://") {
        Some((scheme, rest)) if scheme.eq_ignore_ascii_case("https") || scheme.eq_ignore_ascii_case("http") => rest,
        Some(_) => return None,
        None => q,
    };
    let authority = base.split(['/', '?', '#']).next()?;
    if authority.is_empty() || authority.contains('@') || authority.ends_with(':') { return None; }
    let url = if base == q {
        url::Url::parse(&format!("https://{q}"))
    } else {
        url::Url::parse(q)
    }.ok()?;
    let host = url.host_str()?;
    if host.starts_with('.') || host.contains("..") { return None; }
    Some(url.into())
}

fn serve(mut conn: TcpStream, host: &str, ui: &Path, jobs: &SyncSender<Job>) -> io::Result<()> {
    conn.set_read_timeout(Some(Duration::from_secs(3)))?;
    conn.set_write_timeout(Some(Duration::from_secs(3)))?;
    let mut reader = BufReader::new((&conn).take(16384));
    let mut line = String::new();
    reader.read_line(&mut line)?;
    let Some(path) = line.strip_prefix("GET ").and_then(|v| v.split_once(' ')).map(|v| v.0)
        else { return Ok(()) };
    let (page, params) = path.split_once('?').unwrap_or((path, ""));
    let mut valid = false;
    let mut warm = false;
    let mut epoch = 0u64;
    let mut close = 0u64;
    let mut h = String::new();
    loop {
        h.clear();
        if reader.read_line(&mut h)? == 0 { return Ok(()); }
        if h == "\r\n" { break; }
        let Some((key,value)) = h.split_once(':') else { return Ok(()); };
        if key.eq_ignore_ascii_case("x-elutorium-warm") && value.trim()=="1" { warm = true; }
        if key.eq_ignore_ascii_case("x-elutorium-private") { epoch = value.trim().parse().unwrap_or(0); }
        if key.eq_ignore_ascii_case("x-elutorium-end") { close = value.trim().parse().unwrap_or(0); }
        if key.eq_ignore_ascii_case("host") {
            if valid || value.trim() != host { return Ok(()); }
            valid = true;
        }
        if key.eq_ignore_ascii_case("sec-fetch-site") && value.trim() == "cross-site" {
            return write!(conn, "HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n");
        }
    }
    if valid && page == "/veil-end" && close != 0 {
        CLOSED.fetch_max(close, SeqCst);
        if let Some((id,socket)) = PRIVATE_SOCKET.lock().unwrap().as_ref() {
            if *id == close { let _ = socket.shutdown(std::net::Shutdown::Both); }
        }
        let _ = jobs.try_send(Job::Close(close));
        if PRIVATE_SOCKET.lock().unwrap().as_ref().is_some_and(|(id,_)| *id==close) {
            return write!(conn, "HTTP/1.1 202 Accepted\r\nConnection: close\r\n\r\n");
        }
        return write!(conn, "HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n");
    }
    let private = page == "/veil/" || epoch != 0;
    if valid && warm && page == "/worker-status" {
        let active=u8::from(RUNNING.load(SeqCst));
        return write!(conn,"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n{active}");
    }
    if valid && warm && page == "/budget" {
        let age = tab_delay(available_mib());
        return write!(conn, "HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n{age}");
    }
    if valid && warm && page == "/cool" {
        let _ = jobs.try_send(Job::Cool(epoch));
        return write!(conn, "HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n");
    }
    if valid && warm && !private && page == "/warm" {
        let _ = jobs.try_send(Job::Warm);
        return write!(conn, "HTTP/1.1 204 No Content\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n");
    }
    if !valid || !matches!(page, "/" | "/veil/") {
        return write!(conn, "HTTP/1.1 404 Not Found\r\nConnection: close\r\n\r\n");
    }
    let raw = params.split('&').find_map(|p| p.strip_prefix("q=")).unwrap_or("");
    let decoded = decode(raw).unwrap_or_default();
    let q = decoded.trim();
    if q.len() > LIMIT || q.chars().any(char::is_control) { return Ok(()); }
    if private && epoch == 0 && !q.is_empty() {
        return write!(conn, "HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\nOpen a Veil window to search.");
    }
    let force = params.split('&').any(|p| p == "search=1") || q.starts_with("? ");
    let q = q.strip_prefix("? ").unwrap_or(q).trim_start();
    if q.is_empty() {
        let page = fs::read(ui.join(if private {"veil-home.html"} else {"home.html"}))?;
        return send_page(conn, &[&page]);
    } else if let Some(dest) = (!force).then(|| address(q)).flatten() {
        if !private { let _ = jobs.try_send(Job::Cool(epoch)); }
        return write!(conn, "HTTP/1.1 303 See Other\r\nLocation: {dest}\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\nConnection: close\r\n\r\n");
    } else {
        if !force && looks_like_address(q) {
            return write!(conn, "HTTP/1.1 400 Bad Request\r\nCache-Control: no-store\r\nContent-Type: text/plain; charset=utf-8\r\nConnection: close\r\n\r\nInvalid address. To search explicitly, prefix your query with ? followed by a space.");
        }
        let sent = std::time::Instant::now();
        let (reply, result) = mpsc::sync_channel(1);
        let ticket=std::sync::Arc::new(Ticket::default());
        let job=Job::Query { text:q.to_owned(), epoch, reply, ticket:ticket.clone() };
        let response=if jobs.try_send(job).is_err(){None}else{
            conn.set_read_timeout(Some(Duration::from_millis(2)))?;
            loop {
                match result.recv_timeout(Duration::from_millis(180)) {
                    Ok(body)=>break Some(body),
                    Err(RecvTimeoutError::Disconnected)=>break None,
                    Err(RecvTimeoutError::Timeout)=>{}
                }
                if sent.elapsed()>=Duration::from_secs(65) {ticket.cancel();break None;}
                match conn.peek(&mut [0u8;1]) {
                    Err(e) if matches!(e.kind(),io::ErrorKind::TimedOut|io::ErrorKind::WouldBlock|io::ErrorKind::Interrupted)=>{},
                    Ok(n) if n>0=>{},
                    _=>{ticket.cancel();return Ok(());}
                }
            }
        };
        let content=response.unwrap_or_else(|| "<section class=offline><h2>Search unavailable</h2><p>The local search service did not respond. Try again in a moment.</p><form method=get><input type=hidden name=q value=\"@RETRY@\"><input type=hidden name=search value=1><button>Try again</button></form></section>".into());
        if !private && trace_search() {
            eprintln!("Elutorium search total {} ms", sent.elapsed().as_millis());
        }
        let safe = q.replace('&',"&amp;").replace('<',"&lt;").replace('>',"&gt;").replace('"',"&quot;");
        let content = if content.starts_with("<section class=offline>") {
            content.replace("@RETRY@", &safe)
        } else { content };
        let template = fs::read_to_string(ui.join(if private {"veil-results.html"} else {"results.html"}))?;
        let (before,after) = template.split_once("@BODY@").ok_or(io::Error::other("Invalid template"))?;
        let prefix = before.replace("@QUERY@", &safe);
        send_page(conn, &[prefix.as_bytes(),content.as_bytes(),after.as_bytes()])
    }
}

// Write the worker response directly instead of duplicating it in the HTML.
fn send_page(conn: TcpStream, parts: &[&[u8]]) -> io::Result<()> {
    let length: usize = parts.iter().map(|p| p.len()).sum();
    let mut conn = io::BufWriter::new(conn);
    write!(conn, "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nContent-Security-Policy: default-src 'none'; img-src data:; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'\r\nReferrer-Policy: no-referrer\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n",length)?;
    for part in parts { conn.write_all(part)?; }
    conn.flush()
}

fn changed(path: PathBuf, text: &str) -> io::Result<()> {
    if fs::read_to_string(&path).ok().as_deref() == Some(text) { return Ok(()); }
    let temp = path.with_extension("new");
    fs::write(&temp,text)?;
    fs::rename(temp,path)
}

fn run() -> io::Result<()> {
    extern "C" { fn getuid() -> u32; fn umask(mask: u32) -> u32; }
    unsafe {
        umask(0o077);
        if getuid() == 0 { return Err(io::Error::other("Run without sudo")); }
    }
    let dir = env::current_exe()?.parent().unwrap().to_owned();
    let ui = dir.join("ui");
    let root = env::var_os("XDG_DATA_HOME").map(PathBuf::from).filter(|p| p.is_absolute())
        .or_else(|| env::var_os("HOME").map(|h| PathBuf::from(h).join(".local/share")))
        .ok_or(io::Error::other("Missing data directory"))?.join("elutorium");
    fs::create_dir_all(&root)?;
    let lock = File::options().create(true).append(true).open(root.join("lock"))?;
    lock.try_lock().map_err(|_| io::Error::other("Elutorium profile is already in use"))?;
    let profile = root.join("profile");
    let new_profile = !profile.exists();
    if new_profile {
        fs::create_dir(&profile)?;
        fs::copy(ui.join("places.seed"),profile.join("places.sqlite"))?;
    }
    let portfile = root.join("frontend-port");
    let port = fs::read_to_string(&portfile).ok().and_then(|s| s.parse::<u16>().ok())
        .filter(|&v| v>=1024).unwrap_or(0);
    let listener = TcpListener::bind(("127.0.0.1",port)).or_else(|_| TcpListener::bind(("127.0.0.1",0)))?;
    let addr = listener.local_addr()?;
    changed(portfile, &addr.port().to_string())?;
    let home = format!("http://{addr}/");
    let prefs = fs::read_to_string(ui.join("defaults.js"))?
        + &format!("user_pref(\"browser.startup.homepage\", \"{home}\");\n");
    let budget=available_mib().unwrap_or(4096);
    let (images,http)=match budget {0..=511=>(4096,1024),512..=1023=>(8192,2048),1024..=2048=>(12288,3072),_=>(16384,4096)};
    let restore=env::var("ELUTORIUM_RESTORE").as_deref()==Ok("1");
    let prefs=prefs+&format!("user_pref(\"image.mem.surfacecache.max_size_kb\", {images});\nuser_pref(\"browser.cache.memory.capacity\", {http});\nuser_pref(\"browser.sessionstore.resume_from_crash\", {restore});\n");
    changed(profile.join("user.js"), &prefs)?;
    let mut browser = Command::new(dir.join("engine/firefox"));
    if budget>1024 {
        if let Some(runtime)=env::var_os("XDG_RUNTIME_DIR").map(PathBuf::from).filter(|p|p.is_absolute()) {
            let cache=runtime.join("elutorium-cache");
            let ram=fs::read_to_string("/proc/self/mountinfo").unwrap_or_default().lines().any(|line|
                line.contains(" - tmpfs ") && line.split_whitespace().nth(4)==runtime.to_str());
            if ram && fs::create_dir_all(&cache).is_ok() { browser.env("XDG_CACHE_HOME",cache); }
        }
    }
    browser.args(["--name","elutorium","--no-remote","--profile"]).arg(profile);
    if !restore {browser.arg(home);}
    let revision = fs::read_to_string(ui.join("toolbar.sha256"))?;
    let marker = root.join("toolbar.sha256");
    if !new_profile && fs::read_to_string(&marker).ok().as_ref() != Some(&revision) {
        browser.env("MOZ_PURGE_CACHES", "1");
    }
    let mut child = browser.spawn()?;
    let (tx,rx) = mpsc::sync_channel(4);
    let (stop, quit) = mpsc::channel();
    let manager = thread::spawn(move || search(dir,rx));
    thread::spawn(move || {
        use std::sync::{Arc,atomic::{AtomicUsize,Ordering}};
        let active = Arc::new(AtomicUsize::new(0));
        for stream in listener.incoming().flatten() {
            if quit.try_recv().is_ok() { break; }
            if active.load(Ordering::Relaxed) >= 8 { continue; }
            active.fetch_add(1,Ordering::Relaxed);
            let (n,jobs,ui) = (active.clone(), tx.clone(), ui.clone());
            thread::spawn(move || {
                let _ = serve(stream,&addr.to_string(),&ui,&jobs);
                n.fetch_sub(1,Ordering::Relaxed);
            });
        }
    });
    let status = child.wait()?;
    CLOSED.store(u64::MAX, SeqCst);
    if let Some((_,socket))=PRIVATE_SOCKET.lock().unwrap().as_ref() {
        let _=socket.shutdown(std::net::Shutdown::Both);
    }
    let _ = stop.send(());
    let _ = TcpStream::connect(addr);
    for _ in 0..40 {
        if manager.is_finished() { break; }
        thread::sleep(Duration::from_millis(25));
    }
    if !status.success() { return Err(io::Error::other(format!("Gecko exited with {status}"))); }
    changed(marker,&revision)
}

fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        let _ = Command::new("notify-send").arg("Elutorium").arg(e.to_string()).status();
        std::process::exit(1);
    }
}

#[test]
fn routes() {
    assert_eq!(decode("a+b%2Bc").as_deref(), Some("a b+c"));
    assert_eq!(decode("%ZZ"), None);
    assert_eq!(address("example.org/x").as_deref(), Some("https://example.org/x"));
    for (input,host) in [("localhost:8080","localhost:8080"), ("192.168.1.1","192.168.1.1"),
        ("bücher.de","xn--bcher-kva.de"), ("[::1]:8000","[::1]:8000")] {
        assert_eq!(address(input), Some(format!("https://{host}/")));
    }
    assert!(looks_like_address("localhost:99999/?key=secret"));
    assert!(address("localhost:99999/?key=secret").is_none());
    for query in ["café crème", ".NET 8", "node.js tutorial", "node.js leçon 1"] {
        assert!(!looks_like_address(query));
        assert!(address(query).is_none());
    }
    for local in ["192.168.1.1 admin", "router.local admin", "localhost:8080 test",
                  "example.org ?token=private", "https://bad host/path", "node.js"] {
        assert!(looks_like_address(local));
    }
    for invalid in ["search words","javascript:alert(1)","https://u@x","https://a\r\nx:1"] {
        assert!(address(invalid).is_none());
    }
}

#[test]
fn normal_search_bursts() {
    let mut last = None;
    let now = std::time::Instant::now();
    for (offset, idle) in [(0,5),(8,20),(38,5)] {
        assert_eq!(normal_idle(&mut last,now+Duration::from_secs(offset)),Duration::from_secs(idle));
    }
}

#[test]
fn address_requests_bypass_search() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let host = listener.local_addr().unwrap();
    // A rendezvous channel with no waiting receiver makes a search fall
    // through to the missing template immediately, without starting Python.
    let (tx, _rx) = mpsc::sync_channel(0);
    for (q, expected) in [
        ("localhost%3A8080", "303 See Other\r\nLocation: https://localhost:8080/"),
        ("192.168.1.1", "303 See Other\r\nLocation: https://192.168.1.1/"),
        ("localhost:65536%2F%3Ftoken%3Dprivate", "400 Bad Request"),
        ("https%3A%2F%2Fuser%40host", "400 Bad Request"),
        ("javascript:alert(1)", "400 Bad Request"),
    ] {
        let mut client = TcpStream::connect(host).unwrap();
        write!(client, "GET /?q={q} HTTP/1.1\r\nHost: {host}\r\n\r\n").unwrap();
        serve(listener.accept().unwrap().0, &host.to_string(), Path::new("/nonexistent"), &tx).unwrap();
        let mut response = String::new();
        client.read_to_string(&mut response).unwrap();
        assert!(response.starts_with(&format!("HTTP/1.1 {expected}")), "{response}");
    }
}

#[test]
fn large_page_preserves_length_and_order() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let mut client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
    let server = listener.accept().unwrap().0;
    let sender = thread::spawn(move || {
        let data = vec![b'x'; 4_194_304];
        send_page(server, &["é".as_bytes(), &data, b"end"]).unwrap();
    });
    let mut wire = String::new();
    client.read_to_string(&mut wire).unwrap();
    sender.join().unwrap();
    let (headers, page) = wire.split_once("\r\n\r\n").unwrap();
    assert!(headers.lines().any(|h| h == "Content-Length: 4194309"));
    assert_eq!(page.len(), 4_194_309);
    assert!(page.strip_prefix('é').unwrap().strip_suffix("end").unwrap().bytes().all(|b| b == b'x'));
}
