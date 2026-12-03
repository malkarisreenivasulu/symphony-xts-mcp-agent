"use strict";
const $ = (id) => document.getElementById(id);
let widget,
  selection = null,
  timer = null,
  active = false,
  refreshing = false,
  cycle = 0;
const plots = [];
function show(message) {
  $("status").textContent = message;
}
function warn(messages) {
  $("warnings").replaceChildren(
    ...messages.map((message) => {
      const li = document.createElement("li");
      li.textContent = message;
      return li;
    }),
  );
}
async function get(path) {
  const response = await fetch(path, { signal: AbortSignal.timeout(15000) });
  const result = await response.json();
  if (!result.ok) {
    if (result.error === "RATE_LIMITED") stop();
    throw new Error(result.message || "Request failed.");
  }
  return result;
}
function stop() {
  clearTimeout(timer);
  active = false;
  $("auto").textContent = "Start auto refresh";
}
function draw(analysis) {
  plots.splice(0).forEach((p) => p.remove());
  widget.series.setData(analysis.bars, { confirmation: "confirmed" });
  const line = (key, color, pane = 0) => {
    if (!analysis.series[key]?.some((v) => v != null)) return;
    const plot = widget.chart.addSeries("line", {
      paneIndex: pane,
      style: {
        title: key,
        color,
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: false,
      },
    });
    plot.setData(
      analysis.bars.map((b, i) =>
        analysis.series[key][i] == null
          ? { time: b.time }
          : { time: b.time, value: analysis.series[key][i] },
      ),
    );
    plots.push(plot);
  };
  line("ma_fast", "#58b7ff");
  line("ma_slow", "#efb85c");
  line("supertrend", "#c995ff");
  line("vwap", "#51d5cb");
  line("rsi", "#efb85c", 1);
  line("adx", "#58b7ff", 2);
  line("di_plus", "#70db9b", 2);
  line("di_minus", "#ef8c95", 2);
  widget.chart.setPaneWeight(0, 6);
  for (let i = 1; i < widget.chart.panes().length; i++)
    widget.chart.setPaneWeight(i, 1.5);
  $("trend").textContent = analysis.trend.state.replaceAll("_", " ");
  $("trend").className = analysis.trend.state;
  $("checks").replaceChildren(
    ...Object.entries(analysis.trend.checks || {}).map(([key, value]) => {
      const row = document.createElement("div");
      row.className = "check";
      const label = document.createElement("span"),
        v = document.createElement("span");
      label.textContent = key.toUpperCase();
      v.textContent = value;
      v.className = value;
      row.append(label, v);
      return row;
    }),
  );
  $("metrics").replaceChildren(
    ...Object.entries(analysis.latest)
      .filter(([key]) => key !== "supertrend_direction")
      .flatMap(([key, value]) => {
        const term = document.createElement("dt"),
          val = document.createElement("dd");
        term.textContent = key.replaceAll("_", " ").toUpperCase();
        val.textContent =
          value == null
            ? "—"
            : value.toLocaleString("en-IN", { maximumFractionDigits: 2 });
        return [term, val];
      }),
  );
  $("count").textContent = `${analysis.bars.length} completed bars · IST`;
  warn(analysis.warnings);
}
async function history(fit = false) {
  const end = Math.floor(Date.now() / 1000),
    start = end - selection.days * 86400;
  const result = await get(
    `/api/history?segment=${selection.segment}&instrument=${selection.instrument}&interval=${selection.interval}&from=${start}&to=${end}`,
  );
  if (!result.data.analysis) {
    warn(result.data.warnings || ["No broker candles available."]);
    show("No candles returned; the previous chart remains visible.");
    return;
  }
  widget.setSymbol(`${selection.segment}:${selection.instrument}`, "XTS");
  widget.setInterval(selection.interval);
  draw(result.data.analysis);
  if (fit) widget.chart.fitContent();
  $("title").textContent =
    `Segment ${selection.segment} / ${selection.instrument} · ${selection.interval}`;
  $("source").textContent =
    `Candle snapshot received ${new Date(result.fetched_at).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata" })} IST`;
  show(
    "Completed candles loaded. Quote refresh does not fabricate candle highs/lows.",
  );
}
async function quote() {
  const result = await get(
    `/api/quote?segment=${selection.segment}&instrument=${selection.instrument}`,
  );
  const q = result.data.quotes.find(
    (q) =>
      Number(q.ExchangeInstrumentID) === selection.instrument &&
      Number(q.ExchangeSegment) === selection.segment,
  );
  const price = q?.Touchline?.LastTradedPrice ?? q?.LastTradedPrice;
  $("price").textContent = Number.isFinite(price)
    ? price.toLocaleString("en-IN", { maximumFractionDigits: 4 })
    : "Unavailable";
  $("received").textContent =
    `Received ${new Date(result.fetched_at).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata" })} IST · provider freshness unverified`;
}
async function tick() {
  if (!active) return;
  if (!document.hidden && !refreshing) {
    refreshing = true;
    try {
      await quote();
      if (cycle++ % 6 === 0) await history();
    } catch (error) {
      show(`${error.message} Last successful chart retained.`);
      warn([
        error.message,
        "A retained chart/quote is historical until the next successful refresh.",
      ]);
    } finally {
      refreshing = false;
    }
  }
  if (active) timer = setTimeout(tick, 5000);
}
async function init() {
  try {
    widget = OpenAlgoCharts.widget.createWidget("#chart", {
      symbol: "XTS",
      interval: "5m",
      theme: "dark",
      timezone: "Asia/Kolkata",
      topbar: false,
      statusline: false,
      panels: false,
      branding: false,
    });
    await widget.ready;
    $("fit").onclick = () => widget.chart.fitContent();
    $("studies").onclick = () => widget.openIndicatorPicker();
    $("load").onclick = async () => {
      if (refreshing) return;
      stop();
      const values = {
        segment: Number($("segment").value),
        instrument: Number($("instrument").value),
        interval: $("interval").value,
        days: Number($("days").value),
      };
      if (
        !Number.isInteger(values.instrument) ||
        values.instrument < 1 ||
        values.instrument > 2147483647 ||
        !Number.isInteger(values.days) ||
        values.days < 1 ||
        values.days > 31
      ) {
        show("Choose a valid instrument ID and 1–31 history days.");
        return;
      }
      selection = values;
      refreshing = true;
      $("load").disabled = true;
      show("Reading your broker candles…");
      try {
        await history(true);
        await quote();
      } catch (error) {
        show(error.message);
        warn([error.message]);
      } finally {
        refreshing = false;
        $("load").disabled = false;
      }
    };
    $("auto").onclick = () => {
      if (active) {
        stop();
        show("Auto refresh stopped. Chart retained.");
        return;
      }
      if (!selection) {
        show("Load an instrument before starting auto refresh.");
        return;
      }
      active = true;
      cycle = 0;
      $("auto").textContent = "Stop auto refresh";
      tick();
    };
  } catch (error) {
    show(`Chart startup failed: ${error.message}`);
  }
}
window.addEventListener("pagehide", stop);
init();
