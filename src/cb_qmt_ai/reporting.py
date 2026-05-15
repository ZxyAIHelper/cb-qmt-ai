from __future__ import annotations

from datetime import date, datetime
import html
import json
from pathlib import Path
from typing import Any

import pandas as pd


def generate_report_page(
    output_path: Path,
    metrics: pd.DataFrame,
    recommendations: pd.DataFrame,
    holdings: pd.DataFrame,
    source: str,
) -> Path:
    metrics_records = _frame_records(metrics)
    recommendation_records = _frame_records(recommendations)
    holdings_records = _frame_records(holdings)

    top_recommendation = recommendation_records[0] if recommendation_records else {}
    top_strategy_id = str(top_recommendation.get("strategy_id", ""))
    metrics_by_strategy = {
        str(record.get("strategy_id", "")): record
        for record in metrics_records
    }
    top_metrics = metrics_by_strategy.get(top_strategy_id, {})

    payload = {
        "source": source,
        "metrics": metrics_records,
        "recommendations": recommendation_records,
        "holdings": holdings_records,
    }

    html_text = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>cb-qmt-ai Report</title>
  <style>
    :root {{
      color-scheme: light;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    body {{
      margin: 0;
      background: #f5f7fa;
      color: #1f2933;
    }}
    main {{
      max-width: 1080px;
      margin: 0 auto;
      padding: 24px;
    }}
    section {{
      background: #fff;
      border: 1px solid #d9e2ec;
      border-radius: 10px;
      padding: 20px;
      margin-bottom: 20px;
    }}
    h1, h2 {{
      margin: 0 0 16px;
    }}
    .summary-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 12px;
    }}
    .summary-card {{
      background: #f5f7fa;
      border-radius: 8px;
      padding: 12px;
    }}
    .summary-card strong {{
      display: block;
      font-size: 12px;
      color: #52606d;
      margin-bottom: 4px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
    }}
    th, td {{
      padding: 10px 12px;
      border-bottom: 1px solid #e4e7eb;
      text-align: left;
      vertical-align: top;
    }}
    th {{
      background: #f5f7fa;
      font-weight: 600;
    }}
    .table-wrap {{
      overflow-x: auto;
    }}
    .empty-state {{
      color: #7b8794;
      margin: 0;
    }}
    label, select {{
      font: inherit;
    }}
    select {{
      margin-bottom: 16px;
      padding: 6px 8px;
    }}
  </style>
</head>
<body>
  <main>
    <section>
      <h1>cb-qmt-ai Report</h1>
      <div class="summary-grid">
        {_summary_card("Source", source)}
        {_summary_card("Recommended Strategy", top_recommendation.get("strategy_name", "N/A"))}
        {_summary_card("Recommendation Score", _format_number(top_recommendation.get("recommendation_score")))}
        {_summary_card("Annualized Return", _format_percent(top_metrics.get("annualized_return")))}
        {_summary_card("Max Drawdown", _format_percent(top_metrics.get("max_drawdown")))}
        {_summary_card("Sharpe Ratio", _format_number(top_metrics.get("sharpe_ratio")))}
      </div>
    </section>
    <section>
      <h2>Strategy Ranking</h2>
      {_render_table(
          recommendation_records,
          [
              ("strategy_name", "Strategy"),
              ("strategy_id", "Strategy ID"),
              ("recommendation_score", "Recommendation Score"),
          ],
          empty_message="No recommendations available.",
      )}
      {_render_table(
          metrics_records,
          [
              ("strategy_name", "Strategy"),
              ("style_tag", "Style"),
              ("annualized_return", "Annualized Return"),
              ("max_drawdown", "Max Drawdown"),
              ("annualized_volatility", "Annualized Volatility"),
              ("sharpe_ratio", "Sharpe Ratio"),
              ("recent_3m_return", "Recent 3M Return"),
              ("recent_6m_return", "Recent 6M Return"),
              ("selected_count", "Selected Count"),
          ],
          empty_message="No metrics available.",
      )}
    </section>
    <section>
      <h2>Recommended Holdings</h2>
      <label for="strategy-selector">Strategy:</label>
      <select id="strategy-selector"></select>
      <div id="holdings-table">
        {_render_table(
            [record for record in holdings_records if str(record.get("strategy_id", "")) == top_strategy_id]
            if top_strategy_id
            else holdings_records,
            [
                ("symbol", "Symbol"),
                ("bond_name", "Bond Name"),
                ("target_weight", "Target Weight"),
                ("price", "Price"),
                ("score", "Score"),
            ],
            empty_message="No holdings available.",
        )}
      </div>
    </section>
  </main>
  <script>
    window.REPORT_DATA = {json.dumps(payload, ensure_ascii=False)};

    (function () {{
      var selector = document.getElementById("strategy-selector");
      var tableContainer = document.getElementById("holdings-table");
      var recommendations = window.REPORT_DATA.recommendations || [];
      var holdings = window.REPORT_DATA.holdings || [];

      function escapeHtml(value) {{
        return String(value)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function renderHoldings(strategyId) {{
        var rows = holdings.filter(function (row) {{
          return !strategyId || String(row.strategy_id || "") === String(strategyId);
        }});
        if (!rows.length) {{
          tableContainer.innerHTML = '<p class="empty-state">No holdings available.</p>';
          return;
        }}

        var html = '<div class="table-wrap"><table><thead><tr>' +
          '<th>Symbol</th><th>Bond Name</th><th>Target Weight</th><th>Price</th><th>Score</th>' +
          '</tr></thead><tbody>';

        rows.forEach(function (row) {{
          html += '<tr>' +
            '<td>' + escapeHtml(row.symbol || "") + '</td>' +
            '<td>' + escapeHtml(row.bond_name || "") + '</td>' +
            '<td>' + escapeHtml(row.target_weight || "") + '</td>' +
            '<td>' + escapeHtml(row.price || "") + '</td>' +
            '<td>' + escapeHtml(row.score || "") + '</td>' +
            '</tr>';
        }});

        html += '</tbody></table></div>';
        tableContainer.innerHTML = html;
      }}

      recommendations.forEach(function (item, index) {{
        var option = document.createElement("option");
        option.value = item.strategy_id || "";
        option.textContent = item.strategy_name || item.strategy_id || ("Strategy " + (index + 1));
        selector.appendChild(option);
      }});

      if (!selector.options.length) {{
        var fallbackOption = document.createElement("option");
        fallbackOption.value = "";
        fallbackOption.textContent = "All holdings";
        selector.appendChild(fallbackOption);
      }}

      selector.addEventListener("change", function (event) {{
        renderHoldings(event.target.value);
      }});

      renderHoldings(selector.value);
    }})();
  </script>
</body>
</html>
"""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_text, encoding="utf-8")
    return output_path


def _frame_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    if frame.empty:
        return []

    records: list[dict[str, Any]] = []
    normalized = frame.where(pd.notna(frame), None)
    for row in normalized.to_dict("records"):
        record: dict[str, Any] = {}
        for key, value in row.items():
            if hasattr(value, "item"):
                value = value.item()
            if isinstance(value, pd.Timestamp):
                value = _serialize_temporal_value(value)
            elif isinstance(value, datetime):
                value = _serialize_temporal_value(value)
            elif isinstance(value, date):
                value = value.isoformat()
            record[str(key)] = value
        records.append(record)
    return records


def _serialize_temporal_value(value: datetime) -> str:
    if value.hour == 0 and value.minute == 0 and value.second == 0 and value.microsecond == 0:
        return value.date().isoformat()
    return value.isoformat()


def _summary_card(label: str, value: Any) -> str:
    return (
        '<div class="summary-card">'
        f"<strong>{html.escape(label)}</strong>"
        f"<span>{html.escape(str(value or 'N/A'))}</span>"
        "</div>"
    )


def _render_table(
    rows: list[dict[str, Any]],
    columns: list[tuple[str, str]],
    *,
    empty_message: str,
) -> str:
    if not rows:
        return f'<p class="empty-state">{html.escape(empty_message)}</p>'

    header_html = "".join(f"<th>{html.escape(label)}</th>" for _, label in columns)
    body_rows = []
    for row in rows:
        cells = "".join(
            f"<td>{html.escape(_display_value(row.get(key), key))}</td>"
            for key, _ in columns
        )
        body_rows.append(f"<tr>{cells}</tr>")
    body_html = "".join(body_rows)
    return f'<div class="table-wrap"><table><thead><tr>{header_html}</tr></thead><tbody>{body_html}</tbody></table></div>'


def _display_value(value: Any, key: str) -> str:
    if value is None or value == "":
        return ""
    if "return" in key or "drawdown" in key or "volatility" in key or key == "target_weight":
        return _format_percent(value)
    if isinstance(value, (int, float)):
        return _format_number(value)
    return str(value)


def _format_percent(value: Any) -> str:
    if not isinstance(value, (int, float)):
        return str(value or "")
    return f"{value:.2%}"


def _format_number(value: Any) -> str:
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return str(value or "")
