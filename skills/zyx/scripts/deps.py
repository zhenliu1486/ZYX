#!/usr/bin/env python3
"""deps.py — 读取 deps/manifest.json，供 doctor / updater / install 脚本共用。

子命令：
  host-dirs                打印展开后的宿主 skills 目录（每行一个，$HOME 已展开）
  deps                     打印依赖行：id\x1fdir\x1fsource\x1frequired_in\x1fparent\x1furl\x1finstall\x1fnotes
                            required_in 为逗号分隔的 profile 名（空=任何 profile 都不强制）
  git-repos                仅打印 source=git 的依赖：id\tdir\turl
  get-dir <dir> <field>    按目录名取字段（url/install/source/required/parent/notes）
  bundled-dirs             仅打印 source=bundled 的目录名（安装器的唯一安装清单）
  retired                  打印退役目录：dir\x1freplaced_by\x1fsince
  profiles                 打印安装档位：name\x1flabel\x1frequires\x1fdescription\x1f是否默认
  default-profile          打印默认档位名
  mirrors                  打印运行期素材镜像：dir\x1ffrom\x1fto
  version                  打印清单声明的 zyx_version（供版本一致性检查用）

脚本不在 shell 里硬编码依赖清单；新增/调整依赖只改 manifest.json。
"""
import json
import os
import sys

ZYX_DIR = os.environ.get("ZYX_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.environ.get("ZYX_MANIFEST") or os.path.join(ZYX_DIR, "deps", "manifest.json")


def load():
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)


def expand(path: str) -> str:
    return path.replace("$HOME", os.path.expanduser("~"))


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "deps"
    data = load()

    if cmd == "host-dirs":
        for d in data.get("host_dirs", []):
            print(expand(d))
        return 0

    if cmd == "git-repos":
        for dep in data["dependencies"]:
            if dep["source"] == "git":
                print("\t".join([dep["id"], dep["dir"], dep["url"] or "",
                                 dep.get("pin") or ""]))
        return 0

    if cmd == "bundled-dirs":
        for dep in data["dependencies"]:
            if dep.get("source") == "bundled" and dep.get("dir"):
                print(dep["dir"])
        return 0

    if cmd == "retired":
        for item in data.get("retired", []):
            print("\x1f".join([item.get("dir", ""), item.get("replaced_by", ""), item.get("since", "")]))
        return 0

    if cmd == "mirrors":
        for dep in data["dependencies"]:
            m = dep.get("mirror") or {}
            if m.get("from") and m.get("to"):
                print("\x1f".join([dep["dir"], m["from"], m["to"]]))
        return 0

    if cmd == "version":
        print(data.get("zyx_version", ""))
        return 0

    if cmd == "profiles":
        default = data.get("default_profile", "minimal")
        for name, info in (data.get("profiles") or {}).items():
            mark = "*" if name == default else " "
            print("\x1f".join([name, info.get("label", ""),
                               ",".join(info.get("requires", [])),
                               info.get("description", ""), mark]))
        return 0

    if cmd == "default-profile":
        print(data.get("default_profile", "minimal"))
        return 0

    if cmd == "get-dir":
        target = sys.argv[2]
        field = sys.argv[3]
        for dep in data["dependencies"]:
            if dep["dir"] == target:
                v = dep.get(field)
                print("" if v is None else v)
                return 0
        print("", end="")
        return 1

    # deps
    for dep in data["dependencies"]:
        if "required_in" in dep:
            required = ",".join(dep.get("required_in") or [])
        else:  # 旧清单兼容
            required = "all" if dep.get("required") else ""
        row = [
            dep["id"],
            dep["dir"],
            dep["source"],
            required,
            dep.get("parent") or "",
            dep.get("url") or "",
            dep.get("install") or "",
            dep.get("notes") or "",
        ]
        print("\x1f".join(row))
    return 0


if __name__ == "__main__":
    sys.exit(main())
