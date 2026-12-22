# perms — explain Linux file permissions in plain words

Say what a file's permissions mean, and flag the dangerous ones like 777 and setuid.

Live page: **https://shakra000.github.io/shakra-linux-perms/**

> **بالعربية:** أداة لينكس تقرأ صلاحيات الملفات وتشرحها بالكلمات، وتنبّهك على الصلاحيات الخطيرة مثل 777 و setuid، مع صفحة ويب تجرّبها في المتصفح.

**Try it in your browser:** https://shakra000.github.io/shakra-linux-perms/

Read what a file's permissions actually allow, and spot the ones that are dangerous. Read-only: this tool never changes a permission.

## Why

`ls -l` gives you `-rwxr-xr-x` and leaves you to decode it. Then someone hands you a script that says `chmod 777` and you copy it, because it makes the error go away.

`perms` prints the mode of every file in a folder in plain words, and flags the settings that actually matter: world-writable files, folders anyone can delete from, and setuid programs that run as their owner.

## Use it

One line, no install step:

```bash
curl -fsSL -o ~/.local/bin/perms https://raw.githubusercontent.com/shakra000/shakra-linux-perms/main/perms.py && chmod +x ~/.local/bin/perms && perms ~/Downloads
```

Or clone and run it in place:

```bash
git clone https://github.com/shakra000/shakra-linux-perms.git
cd shakra-linux-perms
python3 perms.py ~/Downloads
```

## What it prints

```
MODE        OCTAL OWNER     GROUP     PATH
drwxr-xr-x  0755  majeda    users     /home/majeda/Downloads/notes
-rw-r--r--  0644  majeda    users     /home/majeda/Downloads/notes.txt
drwxrwxrwx  0777  majeda    users     /home/majeda/Downloads/photos
            ! world-writable folder: anyone on the machine can add or delete files in it
-rw-------  0600  majeda    users     /home/majeda/Downloads/private.key
-rwxr-xr-x  0755  majeda    users     /home/majeda/Downloads/script.sh

5 entries, 1 of them risky
```

## Explaining one mode

```bash
perms --explain 755
```

```
0755 = -rwxr-xr-x

owner  rwx  read, write, execute
group  r-x  read, execute
other  r-x  read, execute
```

```bash
perms --explain 4755
```

```
4755 = -rwsr-xr-x

owner  rws  read, write, execute
group  r-x  read, execute
other  r-x  read, execute

! setuid: runs with the file owner's permissions, not the person running it
```

It takes octal (`755`), symbolic (`rwxr-xr-x`) or a pasted `ls -l` mode (`drwxr-xr-x`).

## Options

| Option | What it does |
| --- | --- |
| `paths` | Files or folders. A folder lists what is inside it. Default: the current folder. |
| `-r`, `--recursive` | Walk into folders. |
| `--risky` | Only show the entries with a warning. |
| `--explain MODE` | Explain one mode in words instead of listing files. |
| `--json` | Machine readable output for scripts. |

## What counts as risky

- **World-writable** (`o+w`): anyone on the machine can change the file.
- **World-writable folder without the sticky bit**: anyone can add or delete files in it.
- **Sticky bit on a shared folder**: reported as the safe version of the above, the way `/tmp` works.
- **setuid**: the program runs with the owner's permissions, not yours.
- **setgid**: it runs with the file's group, and in a folder, new files inherit that group.
- **No read permission for the owner**, or a folder without execute: reported, because it usually means something went wrong.

## In the browser

The same idea as a page: https://shakra000.github.io/shakra-linux-perms/ takes `755`, `rwxr-xr-x` or `drwxr-xr-x`, or you tick the boxes, and it shows the symbolic mode, the octal number, what each group can do, and the warnings. It also prints the `chmod` command to copy. The page never touches a real file; it only reads what you type.

## Tests

```bash
python3 tests/test_perms.py
```

Seventeen checks: symbolic and octal formatting, the setuid/setgid/sticky letters, each class keeping its own rights, the risk rules (world-writable file, folder, sticky folder, setuid), parsing `rwxr-xr-x` back to a number and rejecting junk, the JSON output, the `--risky` filter, and `--explain`.

## One honest limit

The tool shows the permission bits, which is the part people get wrong. It does not show ACLs, SELinux labels or which user actually owns the process, so a file can look safe here and still be reachable through a group you did not think about.

## Ideas or something missing?

Email majidayehyashakra@gmail.com, or open an issue here.

## License

MIT. See [LICENSE](LICENSE).
