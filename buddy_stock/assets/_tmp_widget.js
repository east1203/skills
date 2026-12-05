
(function () {
  'use strict';
  var META = __TASK_REFRESH_META__;
  var PORTS = [8787, 8788, 8789, 8790, 8791, 8792, 8793, 8794];
  var $ = function (id) { return document.getElementById(id); };
  var st = { base: null, job: null, since: 0, timer: null, startedAt: 0, busy: false, reloading: false };
  var KEY = 'bdTaskRefresh:' + META.task + '/' + (META.date || '');

  function setStatus(html) { $('bd-tr-status').innerHTML = html; }
  function setBusy(b) { st.busy = b; $('bd-tr-btn').classList.toggle('bd-busy', b); }
  function show(el, on) { if (typeof el === 'string') el = $(el); if (el) el.style.display = on ? (el.tagName === 'PRE' ? 'block' : 'inline-block') : 'none'; }
  function panel(open) { $('bd-tr-panel').classList.toggle('bd-open', open); }
  function pushLog(lines) {
    if (!lines || !lines.length) return;
    var el = $('bd-tr-log');
    var arr = (el.textContent ? el.textContent.split('\n') : []).concat(lines);
    if (arr.length > 40) arr = arr.slice(-40);
    el.textContent = arr.join('\n');
    show(el, true);
    el.scrollTop = el.scrollHeight;
  }
  function probeUrl(url) {
    return new Promise(function (resolve) {
      var ctl = new AbortController();
      var t = setTimeout(function () { ctl.abort(); }, 700);
      fetch(url + '/api/status', { signal: ctl.signal }).then(function (r) {
        clearTimeout(t); resolve(r.ok ? url : null);
      }).catch(function () { clearTimeout(t); resolve(null); });
    });
  }
  function findBase() {
    if (st.base) return Promise.resolve(st.base);
    var oe = (location.protocol === 'http:' || location.protocol === 'https:') ? location.origin : '';
    if (oe && /:(8787|8788|8789|8790|8791|8792|8793|8794)$/.test(oe)) {
      return probeUrl(oe).then(function (ok) { st.base = ok || null; return st.base; });
    }
    var tries = PORTS.map(function (p) { return 'http://127.0.0.1:' + p; });
    return Promise.all(tries.map(function (u) { return probeUrl(u); })).then(function (rs) {
      for (var i = 0; i < rs.length; i++) if (rs[i]) { st.base = rs[i]; return st.base; }
      return null;
    });
  }
  function api(path, opts) {
    opts = opts || {};
    opts.mode = 'cors';
    return fetch(st.base + path, opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        d.__status = r.status; return d;
      });
    });
  }

  function inTradingSession() {
    var n = new Date();
    var wd = n.getDay();
    if (wd === 0 || wd === 6) return false;
    var m = n.getHours() * 60 + n.getMinutes();
    return m >= 9 * 60 + 15 && m < 15 * 60 + 5;
  }
  function submit() {
    if (st.busy) return;
    if (META.auto_date && inTradingSession()) {
      if (!window.confirm('当前处于交易时段（09:15–15:05），刷新将生成盘中快照（非盘后终值）。\n仍要继续吗？')) return;
    }
    panel(true);
    setBusy(true);
    show('bd-tr-start', false); show('bd-tr-cancel', false);
    setStatus('⏳ 正在提交刷新任务…');
    findBase().then(function (base) {
      if (!base) {
        setBusy(false);
        setStatus('<span class="bd-err">⚠ 本地服务未运行。</span><br>请先双击 stock_platform 目录下的 start.bat 启动交易工作台，或从平台报告中心打开本报告后重试。');
        return;
      }
      var submitDate = META.auto_date ? '' : (META.date || '');
      return api('/api/jobs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task: META.task, date: submitDate, refresh: !!META.refresh })
      }).then(function (d) {
        if (d.job_id) { startPolling(d.job_id, Date.now()); return; }
        if (d.active && d.active.id) { startPolling(d.active.id, Date.now()); return; }
        setBusy(false);
        setStatus('<span class="bd-err">提交失败：</span>' + (d.error || '未知错误'));
      });
    }).catch(function () {
      setBusy(false);
      setStatus('<span class="bd-err">⚠ 无法连接本地服务。</span><br>若本页是双击打开（file://），浏览器可能拦截了本地请求——请从交易工作台报告中心打开后重试。');
    });
  }

  function startPolling(jid, startedMs) {
    st.job = jid; st.since = 0; st.startedAt = startedMs || Date.now();
    setBusy(true); panel(true);
    show('bd-tr-cancel', true); show('bd-tr-start', false);
    try { localStorage.setItem(KEY, JSON.stringify({ job: jid, ts: st.startedAt })); } catch (e) {}
    setStatus('⏳ 任务 <b>' + jid + '</b> 执行中，正在重跑脚本并原地更新本页…');
    tick();
  }
  function tick() {
    if (!st.job) return;
    clearTimeout(st.timer);
    api('/api/jobs/' + st.job + '?since=' + st.since).then(function (d) {
      if (d.__status === 404) { finish('failed', '任务不存在（服务可能已重启）'); return; }
      pushLog(d.lines);
      if (typeof d.total === 'number') st.since = d.total;
      if (d.status === 'queued' || d.status === 'running') {
        var mins = Math.max(1, Math.round((Date.now() - st.startedAt) / 60000));
        setStatus(d.status === 'queued' ? ('⏳ 排队中… <b>' + st.job + '</b>')
          : ('⏳ 执行中 · 已运行 ' + mins + ' 分钟 · <b>' + st.job + '</b>'));
        st.timer = setTimeout(tick, 2500);
      } else if (d.status === 'success') {
        finish('success');
      } else {
        finish(d.status || 'failed', 'rc=' + (d.rc === undefined || d.rc === null ? '?' : d.rc));
      }
    }).catch(function () { st.timer = setTimeout(tick, 5000); });
  }
  function finish(kind, detail) {
    setBusy(false); show('bd-tr-cancel', false); show('bd-tr-start', true);
    st.job = null;
    try { localStorage.removeItem(KEY); } catch (e) {}
    if (kind === 'success') {
      if (st.reloading) return;
      st.reloading = true;
      setStatus('✅ 已更新，页面将在 1 秒后自动刷新…');
      setTimeout(function () { location.reload(); }, 1100);
      return;
    }
    if (kind === 'canceled') setStatus('已取消任务。可点「开始刷新」重新提交。');
    else if (kind === 'timeout') setStatus('<span class="bd-err">⚠ 任务超时已终止。</span>查看上方日志排查，或稍后重试。');
    else setStatus('<span class="bd-err">❌ 任务失败' + (detail ? '（' + detail + '）' : '') + '。</span>查看上方日志了解原因，可点「开始刷新」重试。');
  }

  function restore() {
    var raw = null;
    try { raw = localStorage.getItem(KEY); } catch (e) {}
    if (!raw) return;
    findBase().then(function (base) {
      if (!base) return;
      var d = null;
      try { d = JSON.parse(raw); } catch (e) { d = null; }
      if (!d || !d.job) return;
      st.startedAt = d.ts || Date.now();
      api('/api/jobs/' + d.job).then(function (j) {
        if (j && (j.status === 'queued' || j.status === 'running')) {
          startPolling(d.job, st.startedAt);
        } else if (j && j.status === 'success') {
          panel(true); st.job = d.job;
          setStatus('✅ 上次刷新已完成，正在刷新页面…');
          finish('success');
        } else {
          try { localStorage.removeItem(KEY); } catch (e2) {}
        }
      }).catch(function () {});
    });
  }

  $('bd-tr-btn').addEventListener('click', function () {
    panel(true);
    if (st.busy || st.job) return;
    submit();
  });
  $('bd-tr-close').addEventListener('click', function () { panel(false); });
  $('bd-tr-cancel').addEventListener('click', function () {
    if (!st.job) return;
    setStatus('正在取消…');
    api('/api/jobs/' + st.job + '/cancel', { method: 'POST' }).then(function (d) {
      if (!d.ok) setStatus('取消失败：任务可能已结束');
    }).catch(function () { setStatus('取消失败：无法连接服务'); });
  });
  $('bd-tr-start').addEventListener('click', function () { submit(); });

  $('bd-tr-target').textContent = ' · ' + (META.title || META.task) + (META.date ? ' · ' + META.date : '');
  setTimeout(restore, 800);
})();
