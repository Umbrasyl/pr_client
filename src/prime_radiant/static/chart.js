// Candlestick chart widget (anywidget) on TradingView Lightweight Charts v5.
// The library is prepended to this module by chart.py and sets window.LightweightCharts.
//
// Python sends:
//   data:    one column-major Float64 buffer: n rows x columns in layout.columns
//   layout:  { n, columns: [...], intraday, volume, overlays: [{name, col, color}], title }
//   markers: [{ time, position, shape, color, text }]
//   height, theme

const UP = "#26a69a";
const DOWN = "#ef5350";
const PALETTE = ["#2962ff", "#ff6d00", "#ab47bc", "#00897b", "#f9a825", "#6d4c41"];

function render({ model, el }) {
  const LWC = window.LightweightCharts;
  const dark = model.get("theme") === "dark";

  const wrap = document.createElement("div");
  wrap.style.position = "relative";
  const title = document.createElement("div");
  title.style.cssText = `font: 600 13px system-ui, sans-serif; padding: 4px 2px; color: ${dark ? "#d1d4dc" : "#191919"}`;
  const container = document.createElement("div");
  container.style.width = "100%";
  container.style.height = `${model.get("height")}px`;
  wrap.append(title, container);
  el.appendChild(wrap);

  const chart = LWC.createChart(container, {
    autoSize: true,
    layout: {
      background: { color: dark ? "#131722" : "#ffffff" },
      textColor: dark ? "#d1d4dc" : "#191919",
      panes: { separatorColor: dark ? "#2a2e39" : "#e0e3eb" },
      // attributionLogo stays at its default (on): required by the licence.
    },
    grid: {
      vertLines: { color: dark ? "#1e222d" : "#f0f3fa" },
      horzLines: { color: dark ? "#1e222d" : "#f0f3fa" },
    },
    rightPriceScale: { borderVisible: false },
    timeScale: { borderVisible: false },
    crosshair: { mode: LWC.CrosshairMode.Normal },
  });

  let series = [];

  function draw() {
    for (const s of series) chart.removeSeries(s);
    series = [];

    const layout = model.get("layout");
    title.textContent = layout.title || "";
    chart.applyOptions({ timeScale: { timeVisible: !!layout.intraday, secondsVisible: false } });

    const dv = model.get("data");
    const buf = new Float64Array(dv.buffer, dv.byteOffset, dv.byteLength / 8);
    const n = layout.n;
    const idx = (name) => layout.columns.indexOf(name);
    const col = (c) => (i) => buf[c * n + i];
    const [t, o, h, l, c] = ["time", "open", "high", "low", "close"].map((k) => col(idx(k)));

    const candles = new Array(n);
    for (let i = 0; i < n; i++) candles[i] = { time: t(i), open: o(i), high: h(i), low: l(i), close: c(i) };
    const main = chart.addSeries(LWC.CandlestickSeries, {
      upColor: UP, downColor: DOWN, wickUpColor: UP, wickDownColor: DOWN, borderVisible: false,
    });
    main.setData(candles);
    series.push(main);

    layout.overlays.forEach((ov, k) => {
      const get = col(idx(ov.col));
      const points = new Array(n);
      for (let i = 0; i < n; i++) {
        const v = get(i);
        points[i] = Number.isFinite(v) ? { time: t(i), value: v } : { time: t(i) }; // gaps
      }
      const line = chart.addSeries(LWC.LineSeries, {
        color: ov.color || PALETTE[k % PALETTE.length], lineWidth: 1.5,
        priceLineVisible: false, lastValueVisible: false, title: ov.name,
      });
      line.setData(points);
      series.push(line);
    });

    if (layout.volume) {
      const v = col(idx("volume"));
      const bars = new Array(n);
      for (let i = 0; i < n; i++) {
        bars[i] = { time: t(i), value: v(i), color: c(i) >= o(i) ? UP + "80" : DOWN + "80" };
      }
      const vol = chart.addSeries(
        LWC.HistogramSeries,
        { priceFormat: { type: "volume" }, priceLineVisible: false, lastValueVisible: false },
        1,
      );
      vol.setData(bars);
      series.push(vol);
      const panes = chart.panes();
      if (panes.length > 1) panes[1].setHeight(Math.round(model.get("height") * 0.22));
    }

    const markers = model.get("markers");
    if (markers && markers.length) LWC.createSeriesMarkers(main, markers);

    chart.timeScale().fitContent();
  }

  draw();
  model.on("change:data", draw);
  model.on("change:layout", draw);
  model.on("change:markers", draw);
  return () => chart.remove();
}

export default { render };
