#!/usr/bin/env python3
"""Checks each row of portusage against servers that this script starts and stops.

    python3 portusage/test.py PATH_TO_PORTUSAGE

Each server is a copy of this file under some name, so python is the runtime of all of
them. A sandbox keeps portusage from every other server of this computer, so a run disturbs
none of them. Their rows are there and are not looked at.
"""
import os, re, shutil, signal, socket, ssl, subprocess, sys, tempfile, threading, time, unicodedata
from concurrent.futures import ThreadPoolExecutor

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
    "missing": status(b"404 Not Found", b"text/html", b"<title>Not this</title>", b"Server: demo/1\r\nX-Powered-By: tea\r\n"),
    "broken": status(b"503 Busy", b"text/plain", b"busy"),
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
              "dual": ["::"], "two": ["127.0.0.1"] * 2, "many": ["127.0.0.1"] * 200}[how]
    doors, port = [], 0
    for place in places:
        family = socket.AF_INET6 if ":" in place else socket.AF_INET
        door = socket.socket(family)
        door.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if place == "::":
            door.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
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


def start(mode, folder, script=os.path.abspath(__file__), more=()):
    child = subprocess.Popen([sys.executable, script, "serve", mode, *more], cwd=folder,
                             stdout=subprocess.PIPE, text=True)
    started.append(child)
    return child


def ports_of(child):
    return [int(word) for word in child.stdout.readline().split()]


def run(program, ports, *words, columns=None):
    """Run it where it can only reach these ports, in a terminal of so many columns or without one."""
    allowed = "".join(f'(allow network-outbound (remote ip "localhost:{port}"))' for port in ports)
    # A sandbox starts no program with the rights of another user unless it lets that one out.
    ps = '(allow process-exec (literal "/bin/ps") (with no-sandbox))'
    rules = f"(version 1)(allow default)(deny network-outbound){allowed}{ps}"
    command = ["sandbox-exec", "-p", rules, program, *map(str, words)]
    begun = time.time()
    if columns is None:
        done = subprocess.run(command, capture_output=True, start_new_session=True)
        return done.stdout.decode(), done.returncode, time.time() - begun
    size = f"stty columns {columns} rows 40; exec \"$@\""
    done = subprocess.run(["script", "-q", "/dev/null", "sh", "-c", size, "sh", *command],
                          capture_output=True, stdin=subprocess.DEVNULL)
    return done.stdout.decode().replace("\r", "").replace("^D\b\b", ""), done.returncode, time.time() - begun


def facts_of(output):
    lines = output.splitlines() or ["?  nothing"]
    return {"what": lines[0].split("  ", 1)[1], **{line[2:15].strip(): line[15:] for line in lines[2:]}}


def main(program):
    wrong = 0

    def check(what, got, wanted):
        nonlocal wrong
        if got != wanted:
            wrong += 1
        print("ok   " if got == wanted else "WRONG", what, repr(got), "" if got == wanted else f"wanted {wanted!r}")

    # The types say that a function may call or start something, but not whom or what.
    here = os.path.dirname(os.path.abspath(__file__))
    source = {name: re.sub(r"//.*", "", open(f"{here}/{name}").read()) for name in os.listdir(here) if name.endswith(".lyr")}
    for word, wanted in {"tcp.connect": ["ask.lyr"], "/ net": [], "run_command": ["run.lyr"], "process.output": ["run.lyr"],
                         "program \"": ["run.lyr"], "fs.write": []}.items():
        check(f"only here: {word}", [name for name in sorted(source) if word in source[name]], wanted)
    check("addresses", re.findall(r'"(127[^"]*|::1)"', source["ask.lyr"]), ["127.0.0.1", "::1"])
    check("programs", re.findall(r'program "(.*?)"', source["run.lyr"]), ["/usr/sbin/lsof", "/bin/ps", "/bin/stty"])

    top = tempfile.mkdtemp(prefix="portusage-")
    for path in ("plain", "shop/.git/worktrees/cart", "shop/deep/er", "cart", "loose/.git", "庭 plan/.git"):
        os.makedirs(f"{top}/{path}")
    for path, text in {"shop/.git/HEAD": "ref: refs/heads/main\n", "cart/.git": f"gitdir: {top}/shop/.git/worktrees/cart\n",
                       "shop/.git/worktrees/cart/HEAD": "ref: refs/heads/fix/total\n",
                       "loose/.git/HEAD": "0123456789abcdef\n"}.items():
        open(f"{top}/{path}", "w").write(text)
    for name in ("my web server.py", "庭 é.py"):
        shutil.copy(__file__, f"{top}/plain/{name}")
    pages = {
        "normal": "Garden plan", "untitled": "no title", "json": "JSON", "text": "plain text",
        "missing": "404", "broken": "503", "moved": "redirect", "banner": "not http", "closes": "not http",
        "tls": "https?", "slow": "Slow page", "never": "no answer", "half": "no title", "split": "Two reads",
        "keeps": "no title", "attributes": "With attributes", "capitals": "Loud", "lines": "Over several lines",
        "entities": "Tom & Ann <3 \"x\" 'y' &lt; &nope; R&D", "escape": "ared bcd", "latin": "Caf\ufffd menu",
        "late": "The real one", "endless": "no title", "empty": "no title",
        "normal@six": "Garden plan", "normal@all": "Garden plan", "normal@dual": "Garden plan",
        "normal@both": "Garden plan",
    }
    folders = {"plain": ("-", None), "shop": ("shop", "main"), "shop/deep/er": ("shop", "main"),
               "cart": ("shop/cart", "fix/total"), "loose": ("loose", "no branch, at 01234567"), "庭 plan": ("庭 plan", None)}
    hidden = "s3cretValue"
    own = os.path.basename(__file__)
    scripts = [
        (own, os.path.abspath(__file__), ["--name", "shop"], f"{own} shop"),
        ("--name=", os.path.abspath(__file__), [f"--key={hidden}", "--name=cart", hidden], f"{own} cart"),
        ("no name", os.path.abspath(__file__), ["--token", hidden, "--names", hidden], own),
        ("path with spaces", f"{top}/plain/my web server.py", [hidden, "--name", "a"], "my web server.py a"),
        ("relative path", "my web server.py", [], "my web server.py"),
        ("other letters", f"{top}/plain/庭 é.py", [], "庭 é.py"),
    ]
    try:
        many = start("never@many", f"{top}/shop")
        paged = [(start(mode, f"{top}/shop"), (mode, page)) for mode, page in pages.items()]
        placed = [(start("normal", f"{top}/{folder}"), (folder, *names)) for folder, names in folders.items()]
        named = [(start("normal", f"{top}/plain", script, more), (case, what)) for case, script, more, what in scripts]
        long = start("japanese", f"{top}/shop")
        two = start("normal@two", f"{top}/shop")
        used = [start("never", f"{top}/shop"), start("never@dual", f"{top}/shop")]
        time.sleep(1.05 - time.time() % 1)
        pair = [start("normal", f"{top}/shop"), start("normal", f"{top}/shop")]
        paged, placed, named = [{ports_of(child)[0]: (child.pid, *wanted) for child, wanted in group} for group in (paged, placed, named)]
        long, *used = [ports_of(child)[0] for child in (long, *used)]
        two, pair, many = ports_of(two), [ports_of(child)[0] for child in pair], ports_of(many)
        mine = [*paged, *placed, *named, long, *two, *used, *pair]
        clients = [socket.create_connection(("127.0.0.1", port)) for port in used]
        # A call whose own end has the number of a port on which somebody else listens.
        six = next(port for port in paged if paged[port][1] == "normal@six")
        clients.append(socket.create_connection(("127.0.0.1", used[0]), source_address=("127.0.0.1", six)))

        output, _, took = run(program, mine)
        rows = {}
        for line in filter(None, output.splitlines()[1:]):
            port, *cells = re.split(r"  +", line)
            assert int(port) not in rows, f"two rows for {port}"
            rows[int(port)] = cells
        with ThreadPoolExecutor(6) as pool:
            views = dict(zip(mine, pool.map(lambda port: run(program, mine, port)[0], mine)))
        facts = {port: facts_of(view) for port, view in views.items()}

        for port, (pid, mode, page) in paged.items():
            what, project, cell, scope, age, users = rows[port]
            check(mode, facts[port]["page"], page)
            check(mode + " in the table", page.startswith(cell.rstrip("…")), True)
            check(mode + " row", (what, project, scope, users, facts[port]["pid"]),
                  (own, "shop", "network" if mode[-4:] in ("@all", "dual") else "this Mac", "-", str(pid)))
            check(mode + " age", re.fullmatch(r"\d+s", age) is not None, True)
        for port, (_, folder, project, branch) in placed.items():
            check(folder, (rows[port][1], facts[port].get("branch")), (project, branch))
        for port, (_, case, what) in named.items():
            check(case, (facts[port]["what"], what.startswith(rows[port][0].rstrip("…"))), (what, True))
        check("cut", rows[long][2][-1], "…")
        check("one row for two addresses", facts[next(p for p in paged if paged[p][1] == "normal@both")]["listens at"].count(","), 1)
        check("two ports of one process", [facts[port].get("also has") for port in two], [str(two[1]), str(two[0])])
        check("started together", [facts[port].get("started with") for port in pair], [str(pair[1]), str(pair[0])])
        check("connected", [rows[port][5] for port in used], [own, own])
        missing = facts[next(p for p in paged if paged[p][1] == "missing")]
        check("server", missing["server"], "demo/1, tea")
        check("started by", facts[two[0]]["started by"].split(", ")[0], own)
        everything = output + "".join(views.values())
        check("no secret", hidden in everything, False)
        check("no path of a folder", [word for word in (top, os.path.expanduser("~")) if word in everything], [])
        check("no control characters", re.findall(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202e]", everything), [])
        groups = [[int(line.split()[0]) for line in part.splitlines()] for part in output.split("\n", 1)[1].split("\n\n")]
        check("sorted in two groups", groups, [sorted(group) for group in groups])
        check("nobody listens", run(program, mine, 1)[:2], ("", 1))
        check("a wrong word", run(program, mine, "65536")[1], 2)
        for columns, last in ((80, "AGE"), (99, "AGE"), (100, "USED BY"), (120, "USED BY")):
            lines = run(program, mine, columns=columns)[0].splitlines()
            wide = max(sum(1 + (unicodedata.east_asian_width(c) in "WF") for c in line) for line in lines)
            check(f"{columns} columns", (lines[0].endswith(last), wide <= min(columns, 100)), (True, True))
        check("within 3 seconds", took < 3, True)
        print(f"     {took:.2f} s")

        output, _, took = run(program, [*mine, *many])
        silent = sum(int(line.split()[0]) in many and "no answer" in line for line in output.splitlines()[1:] if line)
        check("200 more silent ports", (len(many), silent), (200, 200))
        check("they wait at the same time", took < 4, True)
        print(f"     {took:.2f} s")
    finally:
        for child in started:
            child.kill()
            child.wait()
        shutil.rmtree(top)
    print("all as expected" if wrong == 0 else f"{wrong} wrong")
    return wrong != 0


if __name__ == "__main__":
    sys.exit(serve(sys.argv[2]) if sys.argv[1] == "serve" else main(os.path.abspath(sys.argv[1])))
