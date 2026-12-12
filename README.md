# MuralDrive 灯箱壁画控制台

## 本机运行

```sh
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -v
python3 -m muraldrive --store /tmp/mural-demo.sqlite demo
python3 -m muraldrive --store /tmp/mural-live.sqlite compose --edition mural-1 \
  --capture examples/initial.jsonl examples/corrected.jsonl --width 3
python3 -m muraldrive bench --rows 1200 --width 60 --rounds 5
python3 -m muraldrive fuzz --rows 192 --rounds 30
python3 -m muraldrive --store /tmp/mural-live.sqlite serve --port 25111
```

有 pytest 的环境也可用 `pytest -q`。CLI 从 JSON 文件（`--json`）或标准输入接收参数。`compile --capture examples/initial.jsonl examples/corrected.jsonl --width 3` 按物理块读进相机样本。`compose --edition <name> --capture ...` 按完整源格面积成幅；也可用 `--json` 传 `{"edition":...,"blocks":[...]}`。服务提供 `/healthz`、`/routes` 和相同业务操作的 `/v1/` 路径。配置、编译、点亮和读回命令见 `docs/SPEC.md`。

项目通过地址级 SQLite 缓冲模拟现场两个控制器。一个库表示一处设备，现场扫描记录每次线序，便于按点亮当时的线序核对旧回执。

## 可选 Docker

```sh
docker compose up --build
```
