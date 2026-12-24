"""Private SearXNG WSGI bridge. No listening socket or HTTP server."""
import json
import socket
import sys


def main():
    fd, source, deps = sys.argv[1:]
    sys.path[:0] = [source, deps]
    from searx.webapp import app
    from werkzeug.test import Client
    client = Client(app, use_cookies=False)
    with socket.socket(fileno=int(fd)) as channel, channel.makefile('rb') as stream:
        channel.sendall(b'{"ready":true}\n')
        for line in stream:
            try:
                response = client.post('/search', data={'q': json.loads(line), 'format': 'json'},
                                       headers={'X-Real-IP': '127.0.0.1'},
                                       environ_overrides={'REMOTE_ADDR': '127.0.0.1'})
                with response:
                    if response.status_code != 200:
                        raise ValueError('Search failed')
                    packet = json.dumps(response.get_json()['results']).encode()
            except Exception:
                packet = b'null'
            channel.sendall(packet + b'\n')


if __name__ == '__main__':
    main()
