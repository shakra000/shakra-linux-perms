#!/usr/bin/env python3
"""perms - read file permissions and see what they actually mean.

    perms.py                 every entry in the current folder
    perms.py ~/Downloads -r  walk a folder
    perms.py --risky .       only the entries worth worrying about
    perms.py --explain 755   what a mode means, in words

Standard library only. Nothing is changed: this tool only reads.
"""

import argparse
import json
import os
import stat
import sys
from pathlib import Path

CLASSES = ("owner", "group", "other")


def symbolic(mode, is_dir=False, is_link=False):
    """drwxr-xr-x style string."""
    text = "l" if is_link else ("d" if is_dir else "-")
    bits = [
        (stat.S_IRUSR, stat.S_IWUSR, stat.S_IXUSR, stat.S_ISUID, "s", "S"),
        (stat.S_IRGRP, stat.S_IWGRP, stat.S_IXGRP, stat.S_ISGID, "s", "S"),
        (stat.S_IROTH, stat.S_IWOTH, stat.S_IXOTH, stat.S_ISVTX, "t", "T"),
    ]
    for read, write, execute, special, special_char, special_upper in bits:
        text += "r" if mode & read else "-"
        text += "w" if mode & write else "-"
        if mode & special:
            text += special_char if mode & execute else special_upper
        else:
            text += "x" if mode & execute else "-"
    return text


def octal(mode):
    return format(stat.S_IMODE(mode), "04o")


CLASS_BITS = (
    (stat.S_IRUSR, stat.S_IWUSR, stat.S_IXUSR),
    (stat.S_IRGRP, stat.S_IWGRP, stat.S_IXGRP),
    (stat.S_IROTH, stat.S_IWOTH, stat.S_IXOTH),
)


def rights(mode, index):
    """What one class (owner/group/other) can do, in words."""
    read, write, execute = CLASS_BITS[index]
    can = []
    if mode & read:
        can.append("read")
    if mode & write:
        can.append("write")
    if mode & execute:
        can.append("execute")
    return ", ".join(can) if can else "nothing"


def risks(mode, is_dir=False):
    """Plain warnings for the permissions that bite people."""
    found = []
    world_write = mode & stat.S_IWOTH
    sticky = mode & stat.S_ISVTX

    if mode & stat.S_ISUID:
        found.append("setuid: runs with the file owner's permissions, not the person running it")
    if mode & stat.S_ISGID:
        found.append("setgid: runs with the file's group, and new files in a folder inherit that group")
    if world_write and is_dir and not sticky:
        found.append("world-writable folder: anyone on the machine can add or delete files in it")
    elif world_write and is_dir and sticky:
        found.append("shared folder with the sticky bit: anyone can add files, only the owner can delete their own")
    elif world_write:
        found.append("world-writable: anyone on the machine can change this file")
    if not mode & stat.S_IRUSR:
        found.append("the owner cannot read it")
    return found


def explain(mode, is_dir=False):
    lines = []
    sym = symbolic(mode, is_dir)
    lines.append("%s = %s" % (octal(mode), sym))
    lines.append("")
    for index, name in enumerate(CLASSES):
        part = sym[1 + index * 3:4 + index * 3]
        lines.append("%-6s %s  %s" % (name, part, rights(mode, index)))
    warnings = risks(mode, is_dir)
    if warnings:
        lines.append("")
        for warning in warnings:
            lines.append("! " + warning)
    return "\n".join(lines)


def describe(path, info):
    mode = info.st_mode
    is_link = stat.S_ISLNK(mode)
    is_dir = stat.S_ISDIR(mode)
    return {
        "path": str(path),
        "type": "link" if is_link else ("folder" if is_dir else "file"),
        "octal": octal(mode),
        "symbolic": symbolic(mode, is_dir, is_link),
        "owner": info.st_uid,
        "group": info.st_gid,
        "risks": [] if is_link else risks(mode, is_dir),
    }


def owner_name(uid):
    try:
        import pwd
        return pwd.getpwuid(uid).pw_name
    except (ImportError, KeyError):
        return str(uid)


def group_name(gid):
    try:
        import grp
        return grp.getgrgid(gid).gr_name
    except (ImportError, KeyError):
        return str(gid)


def collect(targets, recursive):
    """(path, stat result) for everything we were asked about.

    A folder lists what is inside it; with -r, everything underneath as well.
    """
    for target in targets:
        path = Path(target)
        try:
            info = path.stat()
        except OSError as error:
            print("cannot read %s: %s" % (path, error), file=sys.stderr)
            continue

        if not stat.S_ISDIR(info.st_mode):
            yield path, info
            continue

        if recursive:
            for root, dirnames, filenames in os.walk(path):
                for name in sorted(dirnames) + sorted(filenames):
                    child = Path(root) / name
                    try:
                        yield child, child.lstat()
                    except OSError:
                        continue
        else:
            try:
                children = sorted(path.iterdir())
            except OSError as error:
                print("cannot read %s: %s" % (path, error), file=sys.stderr)
                continue
            for child in children:
                try:
                    yield child, child.lstat()
                except OSError:
                    continue


def print_table(rows, show_risks=True):
    if not rows:
        print("Nothing to show.")
        return
    width = max(len(row["path"]) for row in rows)
    print("%-11s %-5s %-9s %-9s %s" % ("MODE", "OCTAL", "OWNER", "GROUP", "PATH"))
    for row in rows:
        print("%-11s %-5s %-9s %-9s %s" % (
            row["symbolic"], row["octal"], row["owner"], row["group"], row["path"]
        ))
        if show_risks and row["risks"]:
            for warning in row["risks"]:
                print("            ! %s" % warning)
    risky = sum(1 for row in rows if row["risks"])
    print()
    print("%d entries, %d of them risky" % (len(rows), risky))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="perms",
        description="Read file permissions and see what they mean.",
    )
    parser.add_argument("paths", nargs="*", default=["."], help="files or folders to read (default: current folder)")
    parser.add_argument("-r", "--recursive", action="store_true", help="walk into folders")
    parser.add_argument("--risky", action="store_true", help="only show entries with a warning")
    parser.add_argument("--explain", metavar="MODE", help="explain one mode, e.g. 755 or rwxr-xr-x")
    parser.add_argument("--json", action="store_true", help="machine readable output")
    args = parser.parse_args(argv)

    if args.explain:
        text = args.explain.strip()
        try:
            if text.isdigit():
                mode = int(text, 8)
            else:
                mode = parse_symbolic(text)
        except ValueError as error:
            print("Cannot read that mode: %s" % error, file=sys.stderr)
            return 2
        print(explain(mode, text.startswith("d")))
        return 0

    rows = []
    for path, info in collect(args.paths, args.recursive):
        row = describe(path, info)
        row["owner"] = owner_name(row["owner"])
        row["group"] = group_name(row["group"])
        if args.risky and not row["risks"]:
            continue
        rows.append(row)

    if args.json:
        print(json.dumps(rows, indent=2))
        return 0

    print_table(rows)
    return 0


def parse_symbolic(text):
    """'rwxr-xr-x' or 'drwxr-xr-x' to a mode."""
    text = text.strip()
    if len(text) == 10:
        text = text[1:]
    if len(text) != 9:
        raise ValueError("%r is not nine permission characters" % text)
    mode = 0
    positions = [
        (stat.S_IRUSR, stat.S_IWUSR, stat.S_IXUSR, stat.S_ISUID),
        (stat.S_IRGRP, stat.S_IWGRP, stat.S_IXGRP, stat.S_ISGID),
        (stat.S_IROTH, stat.S_IWOTH, stat.S_IXOTH, stat.S_ISVTX),
    ]
    for index, (read, write, execute, special) in enumerate(positions):
        chunk = text[index * 3:index * 3 + 3]
        if chunk[0] == "r":
            mode |= read
        elif chunk[0] != "-":
            raise ValueError("%r should start with r or -" % chunk)
        if chunk[1] == "w":
            mode |= write
        elif chunk[1] != "-":
            raise ValueError("%r should have w or - in the middle" % chunk)
        last = chunk[2]
        if last == "x":
            mode |= execute
        elif last in ("s", "t"):
            mode |= execute | special
        elif last in ("S", "T"):
            mode |= special
        elif last != "-":
            raise ValueError("%r ends with an unknown character" % chunk)
    return mode


if __name__ == "__main__":
    sys.exit(main())
