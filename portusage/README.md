# portusage

Shows what runs on each listening TCP port of this Mac: the project from which the
process was started and the title of its page.

```sh
$lyr build portusage/portusage.lyr --out .work/portusage
.work/portusage
python3 portusage/test.py .work/portusage
```

It needs Lyren `43bdbd16` or later, which can call `::1`.
