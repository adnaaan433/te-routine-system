/* Stands in for Google's `google.script.run`: the page calls server functions exactly as before, and this
   passes each call to Python through Streamlit's component messages, one at a time. */
(function () {
  var queue = [], now = null, started = false, timer = null;
  function post(type, data) { parent.postMessage(Object.assign({ isStreamlitMessage: true, type: type }, data), '*'); }
  function next() {
    if (now || !started || !queue.length) return; now = queue.shift();
    post('streamlit:setComponentValue', { dataType: 'json', value: { id: now.id, fn: now.fn, args: now.args } });
    timer = setTimeout(function () { finish({ id: now.id, ok: false, error: 'সার্ভারের উত্তর আসেনি। পাতাটি আবার খুলুন।' }); }, 60000);
  }
  function finish(r) {
    if (!now || !r || r.id !== now.id) return; clearTimeout(timer); var c = now; now = null;
    try { r.ok ? c.good && c.good(r.result) : c.bad && c.bad(new Error(r.error)); } finally { next(); }
  }
  function runner(good, bad) {
    return new Proxy({}, { get: function (_, fn) {
      if (fn === 'withSuccessHandler') return function (f) { return runner(f, bad); };
      if (fn === 'withFailureHandler') return function (f) { return runner(good, f); };
      return function () { queue.push({ id: Date.now().toString(36) + Math.random().toString(36).slice(2), fn: fn, args: [].slice.call(arguments), good: good, bad: bad }); next(); };
    } });
  }
  window.google = { script: { run: runner() } };
  addEventListener('message', function (e) {
    if (e.source !== parent || !e.data || e.data.type !== 'streamlit:render') return;
    if (!started) { started = true; next(); } finish(e.data.args.reply);
  });
  post('streamlit:componentReady', { apiVersion: 1 });
})();
