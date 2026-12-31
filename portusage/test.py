#!/usr/bin/env python3
"""Checks each row of portusage against servers that this script starts and stops.

    python3 portusage/test.py PATH_TO_PORTUSAGE

A sandbox keeps portusage from every other server of this computer, so a run disturbs
none of them. Their rows are there and are not looked at.
"""
import os, re, signal, socket, ssl, subprocess, sys, tempfile, threading, time

HEAD = b"HTTP/1.0 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n\r\n"


def html(body, head=HEAD):
    return [head + body]


def status(code, kind, body=b"", more=b""):
    return [b"HTTP/1.1 %s\r\nContent-Type: %s\r\n%s\r\n" % (code, kind, more) + body]


# What a server sends. A number is a pause in seconds.
SAID = {
    "normal": html(b"<html><head><title>Garden plan</title></head></html>"),
    "untitled": html(b"<p>hello</p>"),
    "json": status(b"200 OK", b"application/json", b'{"title":"no"}'),
    "text": status(b"200 OK", b"text/plain", b"<title>no</title>"),
    "missing": status(b"404 Not Found", b"application/json", b"{}"),
    "moved": status(b"302 Found", b"text/html", b"", b"Location: /login\r\n"),
    "banner": [b"SSH-2.0-test\r\n"],
    "slow": html(b"<title>Slow", HEAD) + [0.6, b" page</title>"],
    "never": [30],
    "half": html(b"<title>Never do") + [30],
    "split": [b"HTT", 0.1, HEAD[3:] + b"<ti", 0.1, b"tle>Two re", 0.1, b"ads</ti", 0.1, b"tle>"],
    "keeps": [b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 13\r\n\r\n<p>hello</p>\n", 30],
    "attributes": html(b"<title data-x='a > b' lang=en>With attributes</title>"),
    "capitals": html(b"<HTML><TITLE>Loud</TITLE>"),
    "lines": html(b"<title>\n   Over\r\n\t several\n lines\n</title>"),
    "entities": html(b"<title>Tom &amp; Ann &lt;3 &quot;x&quot; &#39;y&#x27; &amp;lt; &nope; R&D</title>"),
    "escape": html(b"<title>a\x1b[31mred\x1b[0m \x1b]0;owned\x07b&#27;[2J\xc2\x9b1mc\x00\x08\xe2\x80\xaed</title>"),
    "latin": html(b"<body>\xe9\xe8<title>Caf\xe9 menu</title>"),
    "japanese": html("<title>日本語のとても長い題名がここに入りますので途中で切れるはずですよね</title>".encode()),
    "long": html(b"<title>" + b"word " * 2000 + b"</title>"),
    "late": html(b"<!-- <title>old</title> --><svg><title>icon</title></svg><script>'<title>s</title>'</script>"
                 + b" " * 40000 + b"<title>The real one</title>"),
    "endless": html(b"x" * 300000),
    "empty": html(b"<title> </title>"),
}


def talk(peer, said):
    try:
        for part in said:
            time.sleep(part) if isinstance(part, float | int) else peer.sendall(part)
        peer.shutdown(socket.SHUT_WR)
        peer.recv(1000)
    except OSError:
        pass
    peer.close()


def certificate():
    here = tempfile.mkdtemp()
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=localhost",
                    "-keyout", here + "/k", "-out", here + "/c"], check=True, capture_output=True)
    made = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    made.load_cert_chain(here + "/c", here + "/k")
    return made


def serve(mode):
    """One process of the test: opens its ports, says which and answers until it is killed."""
    name, _, how = mode.partition("@")
    context = certificate() if name == "tls" else None
    places = {"": ["127.0.0.1"], "six": ["::1"], "all": ["0.0.0.0"], "both": ["127.0.0.1", "::1"],
              "many": ["127.0.0.1"] * 200}[how]
    doors, port = [], 0
    for place in places:
        family = socket.AF_INET6 if ":" in place else socket.AF_INET
        door = socket.socket(family)
        door.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        door.bind((place, port if how == "both" else 0))
        door.listen(16)
        port = door.getsockname()[1]
        doors.append(door)
    print(*sorted({door.getsockname()[1] for door in doors}), flush=True)

    def answer(peer):
        if context:
            try:
                context.wrap_socket(peer, server_side=True).close()
            except OSError:
                peer.close()
        elif name == "closes":
            peer.close()
        else:
            if name != "banner":
                peer.recv(4000)
            talk(peer, SAID[name])

    def stand(door):
        while True:
            peer, _ = door.accept()
            threading.Thread(target=answer, args=(peer,), daemon=True).start()

    for door in doors:
        threading.Thread(target=stand, args=(door,), daemon=True).start()
    signal.pause()


started = []


def start(mode, folder):
    child = subprocess.Popen([sys.executable, os.path.abspath(__file__), "serve", mode], cwd=folder,
                             stdout=subprocess.PIPE, text=True)
    started.append(child)
    return child


def ports_of(child):
    return [int(word) for word in child.stdout.readline().split()]


def run(program, ports):
    """Run it where it can only reach these ports."""
    allowed = "".join(f'(allow network-outbound (remote ip "localhost:{port}"))' for port in ports)
    rules = f"(version 1)(allow default)(deny network-outbound){allowed}"
    begun = time.time()
    done = subprocess.run(["sandbox-exec", "-p", rules, program], capture_output=True)
    return done, time.time() - begun


def main(program):
    wrong = 0

    def check(what, got, wanted):
        nonlocal wrong
        if got != wanted:
            wrong += 1
        print("ok   " if got == wanted else "WRONG", what, repr(got), "" if got == wanted else f"wanted {wanted!r}")

    top = tempfile.mkdtemp(prefix="portusage-")
    for path in ("plain", "repo/.git", "repo/deep/er", "tree", "web", "庭 plan/.git"):
        os.makedirs(f"{top}/{path}")
    open(f"{top}/tree/.git", "w").write("gitdir: elsewhere\n")
    open(f"{top}/web/package.json", "w").write("{}")
    pages = {
        "normal": "Garden plan", "untitled": "(no title)", "json": "(JSON)", "text": "(plain text)",
        "missing": "(404, JSON)", "moved": "(redirect)", "banner": "-", "closes": "-", "tls": "(HTTPS)",
        "slow": "Slow page", "never": "(no answer)", "half": "(no title)", "split": "Two reads",
        "keeps": "(no title)", "attributes": "With attributes", "capitals": "Loud", "lines": "Over several lines",
        "entities": "Tom & Ann <3 \"x\" 'y' &lt; &nope; R&D", "escape": "ared bcd", "latin": "Caf\ufffd menu",
        "late": "The real one", "endless": "(no title)", "empty": "(no title)",
        "normal@six": "Garden plan", "normal@all": "Garden plan", "normal@both": "Garden plan",
    }
    folders = {"plain": None, "repo/deep/er": "repo", "tree": "tree", "web": "web", "庭 plan": "庭 plan"}
    try:
        paged = [(start(mode, f"{top}/repo"), (mode, page)) for mode, page in pages.items()]
        placed = [(start("normal", f"{top}/{folder}"), (folder, name)) for folder, name in folders.items()]
        long = [start(mode, f"{top}/repo") for mode in ("japanese", "long")]
        many = start("never@many", f"{top}/repo")
        page_at = {ports_of(child)[0]: wanted for child, wanted in paged}
        project_at = {ports_of(child)[0]: wanted for child, wanted in placed}
        cut = [ports_of(child)[0] for child in long]
        many = ports_of(many)
        mine = [*page_at, *project_at, *cut]
        done, took = run(program, mine)
        output = done.stdout.decode()
        rows = {}
        for line in output.splitlines()[1:]:
            port, project, page = re.match(r"(\d+) +(.+?)  +(.*)$", line).groups()
            assert int(port) not in rows, f"two rows for {port}"
            rows[int(port)] = (project, page)
        for port, (mode, page) in page_at.items():
            check(mode, rows.get(port), ("repo", page))
        for port, (folder, name) in project_at.items():
            found = rows[port][0]
            check(folder, found if name else re.fullmatch(r"\([Pp]ython.*\)", found) is not None, name or True)
        for port in cut:
            check("a long title is cut", rows[port][1][-1], "…")
        check("sorted", list(rows), sorted(rows))
        check("no control characters", re.findall(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202e]", output), [])
        check("within 3 seconds", took < 3, True)
        print(f"     {took:.2f} s")

        done, took = run(program, [*mine, *many])
        silent = sum("(no answer)" in line for line in done.stdout.decode().splitlines())
        check("200 more silent ports", (len(many), silent), (200, 201))
        check("they wait at the same time", took < 4, True)
        print(f"     {took:.2f} s")
    finally:
        for child in started:
            child.kill()
            child.wait()
    print("all as expected" if wrong == 0 else f"{wrong} wrong")
    return wrong != 0


if __name__ == "__main__":
    sys.exit(serve(sys.argv[2]) if sys.argv[1] == "serve" else main(os.path.abspath(sys.argv[1])))
