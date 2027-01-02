# Feeds

`feeds FILE...` reads saved feeds in RSS 2.0, RSS 1.0 and Atom with
`env.std.encoding.xml`. It prints a line of JSON for each feed and one for each entry. A
file that is no feed gets a line with the reason, and the program goes on with the next one.

```sh
lyr=$(cat PATH_TO_LYREN/.work/boot-path)
$lyr build feeds/feeds.lyr --out .work/feeds
.work/feeds saved/*.xml
$lyr test feeds/spec.lyr
```

The status is 0 if all files were read, 1 if one was refused and 2 without a file.

```text
{"file":"tea.xml","format":"rss","title":"Tea","link":"https://example.org/","entries":1}
{"file":"tea.xml","entry":0,"title":"Ice & lemon","link":"https://example.org/1","id":"1","date":"2026-04-19T16:00:39Z","creator":"Ann","summary":"<p>Cold</p>","content":null,"plain":"Cold","categories":["cold","sour"]}
{"file":"page.html","error":"the element html starts no feed"}
```

| File | What it does |
| --- | --- |
| [feeds.lyr](feeds.lyr) | Goes through the files |
| [feed.lyr](feed.lyr) | Makes one `feed` of the three formats, or says why there is none |
| [moment.lyr](moment.lyr) | Reads RFC 3339 with the library, and the dates of RSS by hand |
| [plain.lyr](plain.lyr) | Takes the words out of HTML with `env.std.regex` |
| [record.lyr](record.lyr) | Writes the lines of JSON |
| [spec.lyr](spec.lyr) | Tests with small feeds of our own |

- A field that is missing or empty is `null`. A date that cannot be read keeps its text, as
  in `"unread: soon"`.
- `plain` comes from the description of RSS and the content of Atom. It knows `&amp;`, `&lt;`,
  `&gt;`, `&quot;`, `&apos;` and references by number. Other names such as `&nbsp;` stay as
  they are, because the library has no table of them.
- Content of the type `xhtml` loses its tags, since only the text below an element is read.
- The reader takes UTF-8 and refuses a document that declares entities of its own.
