# presets/（运行镜像，不要在这里手工维护）

真正的预设与素材在仓库根的 `assets/canon-r6-look/`（用户资产，不随技能包提交）。
`install.sh` 安装本技能时会把 `assets/canon-r6-look/` 镜像到这里，供技能按 `presets/<id>/` 直接读。

- 仓库内开发：把 `CANON_LOOK_DIR` 指向 `assets/canon-r6-look`，本目录可以没有内容。
- 新增/修改预设：改 `assets/canon-r6-look/` 里的东西，再重跑 install.sh 刷新镜像。
- 不要在安装副本里改预设：下次安装会被覆盖，改动请回仓库素材目录。
