// Linux launcher. Only the short-lived search child needs Python.
use std::{
    env, fs::{self, File}, io::{self, Read, Write, BufRead, BufReader},
    net::{TcpListener, TcpStream}, os::{fd::OwnedFd, unix::net::UnixStream},
    path::{Path, PathBuf}, process::{Child, Command, Stdio},
    sync::mpsc::{self, SyncSender, RecvTimeoutError}, thread, time::Duration,
};

fn normal_idle(previous: &mut Option<std::time::Instant>, now: std::time::Instant) -> Duration {
    let repeated = previous.replace(now).is_some_and(|last| now.duration_since(last) < Duration::from_secs(30));
    Duration::from_secs(if repeated {20} else {12})
}
const LIMIT: usize = 8192;
// Epoch zero belongs to ordinary browsing. Closing Veil interrupts even a
// blocked worker read. An older close cannot interrupt a newer window group.
static PRIVATE_SOCKET: std::sync::Mutex<Option<(u64, UnixStream)>> = std::sync::Mutex::new(None);
static CLOSED: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
use std::sync::atomic::Ordering::SeqCst;
enum Job {
    Close(u64),
    Warm,
    Query { text: String, epoch: u64, reply: SyncSender<String> },
}
struct Worker { child: Child, socket: UnixStream }

impl Worker {
    fn start(dir: &Path, epoch: u64) -> io::Result<Self> {
        let (socket, other) = UnixStream::pair()?;
        socket.set_read_timeout(Some(Duration::from_secs(30)))?;
        socket.set_write_timeout(Some(Duration::from_secs(3)))?;
        let mut cmd = Command::new(dir.join("runtime/bin/python3.12"));
        if let Some(tmp) = env::var_os("XDG_RUNTIME_DIR") {
            cmd.env("TMPDIR", tmp);
        } else if Path::new("/dev/shm").is_dir() {
            cmd.env("TMPDIR", "/dev/shm");
        }
        cmd.arg("-ISB").arg(dir.join("tools/worker.py"));
        if epoch != 0 {
            let mut active = PRIVATE_SOCKET.lock().unwrap();
            if epoch <= CLOSED.load(SeqCst) { return Err(io::Error::other("Closed private session")); }
            *active = Some((epoch, socket.try_clone()?));
            cmd.arg("--private").stdout(Stdio::null()).stderr(Stdio::null());
        }
        let child = cmd
            .stdin(Stdio::from(OwnedFd::from(other))).spawn()?;
        let mut worker = Self { child, socket };
        let mut ready = [0];
        worker.socket.read_exact(&mut ready)?;
        if ready != *b"R" { return Err(io::Error::other("Search initialization failed")); }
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
        PRIVATE_SOCKET.lock().unwrap().take();
        let _ = self.socket.shutdown(std::net::Shutdown::Both);
        for _ in 0..20 {
            if let Ok(Some(_)) = self.child.try_wait() { return; }
            thread::sleep(Duration::from_millis(25));
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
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
            Job::Warm => {
                if worker.is_none() {
                    epoch = 0;
                    worker = Worker::start(&dir, 0).ok();
                    expires = std::time::Instant::now() + Duration::from_secs(8);
                }
            }
            Job::Query {text, epoch:id, reply} => {
                if id != 0 && id <= CLOSED.load(SeqCst) { continue; }
                if epoch != id { drop(worker.take()); epoch = id; }
                if worker.is_none() { worker = Worker::start(&dir, id).ok(); }
                let result = worker.as_mut().and_then(|w| w.query(&text).ok());
                if let Some(body) = result {
                    expires = std::time::Instant::now() +
                        if id == 0 { normal_idle(&mut previous, std::time::Instant::now()) } else { Duration::from_secs(10) };
                    let _ = reply.send(body);
                } else { worker = None; }
            }
        }
    }
}


fn decode(s: &str) -> Option<String> {
    let mut bytes = s.bytes();
    let mut result = Vec::new();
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

fn address(q: &str) -> Option<String> {
    if !q.bytes().all(|c| c.is_ascii_graphic()) || q.contains('\\') { return None; }
    let explicit = q.starts_with("https://") || q.starts_with("http://");
    let base = if explicit { q.split_once("://")?.1 } else { q };
    let authority = base.split(['/', '?', '#']).next()?;
    let host = match authority.rsplit_once(':') {
        Some((host, port)) if !authority.ends_with(']') => { port.parse::<u16>().ok()?; host }
        _ => authority,
    };
    if host.starts_with('[') && host.ends_with(']') {
        host[1..host.len()-1].parse::<std::net::Ipv6Addr>().ok()?;
    } else {
        if host.is_empty() || !host.bytes().all(|c| c.is_ascii_alphanumeric() || b"-._".contains(&c)) {
            return None;
        }
        if !explicit && host.rsplit_once('.')?.1.len() < 2 { return None; }
    }
    Some(if explicit { q.to_owned() } else { format!("https://{q}") })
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
    loop {
        let mut h = String::new();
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
        return write!(conn, "HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n");
    }
    let private = page == "/veil/" || epoch != 0;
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
    let body = if q.is_empty() {
        fs::read_to_string(ui.join(if private {"veil-home.html"} else {"home.html"}))?
    } else if let Some(dest) = address(q).filter(|_| !params.split('&').any(|p| p == "search=1")) {
        return write!(conn, "HTTP/1.1 303 See Other\r\nLocation: {dest}\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\nConnection: close\r\n\r\n");
    } else {
        let (reply, result) = mpsc::sync_channel(1);
        let content = jobs.try_send(Job::Query { text:q.to_owned(), epoch, reply }).ok()
            .and_then(|_| result.recv_timeout(Duration::from_secs(65)).ok())
            .unwrap_or_else(|| "<p>Search unavailable. Try again.</p>".into());
        let safe = q.replace('&',"&amp;").replace('<',"&lt;").replace('>',"&gt;").replace('"',"&quot;");
        let template = fs::read_to_string(ui.join(if private {"veil-results.html"} else {"results.html"}))?;
        let (before,after) = template.split_once("@BODY@").ok_or(io::Error::other("Invalid template"))?;
        let mut html = before.replace("@QUERY@", &safe);
        html.reserve(content.len()+after.len());
        html.push_str(&content);
        html.push_str(after);
        html
    };
    write!(conn, "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nContent-Security-Policy: default-src 'none'; img-src data:; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'\r\nReferrer-Policy: no-referrer\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n{}",body.len(),body)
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
    changed(profile.join("user.js"), &prefs)?;
    let mut browser = Command::new(dir.join("engine/firefox"));
    browser.args(["--name","elutorium","--no-remote","--profile"]).arg(profile).arg(home);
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
    for invalid in ["search words","javascript:alert(1)","https://u@x","https://a\r\nx:1"] {
        assert!(address(invalid).is_none());
    }
}

#[test]
fn normal_search_bursts() {
    let mut last = None;
    let now = std::time::Instant::now();
    for (offset, idle) in [(0,12),(8,20),(38,12)] {
        assert_eq!(normal_idle(&mut last,now+Duration::from_secs(offset)),Duration::from_secs(idle));
    }
}
