from __future__ import annotations

import json
import os
import socket

import akshare as ak

from cb_qmt_ai.data.akshare_client import AKShareClient, _format_exception


HOSTS = [
    "datacenter-web.eastmoney.com",
    "push2his.eastmoney.com",
    "finance.sina.com.cn",
    "www.jisilu.cn",
]


def _resolve_hosts() -> dict[str, dict[str, str | bool]]:
    results: dict[str, dict[str, str | bool]] = {}
    for host in HOSTS:
        try:
            results[host] = {"ok": True, "ip": socket.gethostbyname(host)}
        except Exception as exc:
            results[host] = {"ok": False, "error": _format_exception(exc)}
    return results


def _run_checks() -> dict[str, dict[str, object]]:
    checks = {
        "bond_zh_cov": lambda: ak.bond_zh_cov().head(3),
        "bond_zh_hs_cov_spot": lambda: ak.bond_zh_hs_cov_spot().head(3),
        "bond_cb_redeem_jsl": lambda: ak.bond_cb_redeem_jsl().head(3),
        "bond_zh_hs_cov_daily_sh118004": lambda: ak.bond_zh_hs_cov_daily(symbol="sh118004").tail(3),
        "stock_zh_a_daily_sh688166": lambda: ak.stock_zh_a_daily(
            symbol="sh688166",
            start_date="20240101",
            end_date="20240201",
            adjust="qfq",
        ).tail(3),
        "stock_zh_a_hist_688166": lambda: ak.stock_zh_a_hist(
            symbol="688166",
            period="daily",
            start_date="20240101",
            end_date="20240201",
            adjust="qfq",
        ).tail(3),
    }
    results: dict[str, dict[str, object]] = {}
    for name, loader in checks.items():
        try:
            frame = loader()
            results[name] = {"ok": True, "rows": int(len(frame)), "columns": list(frame.columns)}
        except Exception as exc:
            results[name] = {"ok": False, "error": _format_exception(exc)}
    return results


def main() -> None:
    client = AKShareClient()
    snapshot = client.fetch_snapshot()
    payload = {
        "proxy_env": {
            key: os.environ[key]
            for key in ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]
            if os.environ.get(key)
        },
        "dns": _resolve_hosts(),
        "akshare_checks": _run_checks(),
        "snapshot_source": snapshot.source,
        "snapshot_rows": {
            "universe": int(len(snapshot.universe)),
            "redeem": int(len(snapshot.redeem)),
        },
        "diagnostics": client.diagnostics,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
