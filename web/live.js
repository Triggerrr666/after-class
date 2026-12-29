import { validate } from '/inputs.mjs';
const $ = (id) => document.getElementById(id);
const esc = (x) =>
  String(x).replace(
    /[&<>"']/g,
    (s) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[s],
  );
const last = (a) => a.notes.findLast((n) => n[0] === 'club')?.[1] || '';
const when = (week, i) =>
  new Date(Date.parse(week + 'T00:00Z') + i * 86400000).toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  });
let example,
  source,
  turn = 0,
  fresh = true;
function status(state, kind = 'ok') {
  $('state').textContent = state;
  $('state').dataset.kind = kind;
}
// Do not let the native textarea silently discard the correction at the end
// of a long paste. Invalidate links immediately and preserve the full text.
function checkedWeek() {
  try {
    const data = validate(currentWeek());
    $('invalid').hidden = true;
    $('invalid').textContent = '';
    $('run').disabled = $('save').disabled = false;
    return data;
  } catch (error) {
    $('invalid').hidden = false;
    $('invalid').textContent = error.message;
    $('run').disabled = $('save').disabled = true;
    $('out').replaceChildren();
    status('Check the input', 'warn');
    return null;
  }
}
function dirty() {
  $('out').replaceChildren();
  $('progress').innerHTML =
    '<p class="sub">' +
    (turn
      ? 'The plan changed. Run the check to refresh it.'
      : 'Run a check to see the proposed pickups and travel gaps.') +
    '</p>';
  if (checkedWeek()) status(turn ? 'Changed' : 'Ready', turn ? 'warn' : 'ok');
}
function setBusy(on) {
  document.querySelectorAll('button,textarea,select,input').forEach((el) => (el.disabled = on));
}
function load(data, sample) {
  // Validate the file before native selects can default to their first option.
  const list = validate(data).activities;
  const cards = list
    .map((a, i) => {
      const options = data.adults
        .map(
          (s, j) =>
            '<option value="' +
            j +
            '" ' +
            (j === a.adult ? 'selected' : '') +
            '>' +
            esc(s) +
            '</option>',
        )
        .join('');
      const label = esc(a.name);
      const shortcut =
        sample === 'monday' && i === 0
          ? '<button id="correct" class="sample">Use the club’s correction</button>'
          : '';
      return (
        '<article><div class="row"><h3>' +
        label +
        '</h3><select aria-label="Pickup by for ' +
        label +
        '" id="adult' +
        i +
        '">' +
        options +
        '</select></div>' +
        '<p class="meta">' +
        when(data.weekOf, a.day) +
        ' · ' +
        esc(data.places[a.place]) +
        ' · Usual pickup ' +
        esc(a.usual) +
        '</p>' +
        '<textarea rows="2" spellcheck="false" autocomplete="off" id="note' +
        i +
        '" aria-label="Latest club notice for ' +
        label +
        '" placeholder="No club note available">' +
        esc(last(a)) +
        '</textarea>' +
        shortcut +
        '</article>'
      );
    })
    .join('');
  source = structuredClone(data);
  turn = 0;
  fresh = true;
  $('week').textContent = list.length + (list.length === 1 ? ' activity' : ' activities');
  $('cards').innerHTML = cards;
  $('cards').scrollTop = 0;
  $('monday').setAttribute('aria-pressed', sample === 'monday');
  $('full').setAttribute('aria-pressed', sample === 'full');
  $('fresh').checked = false;
  $('run').disabled = false;
  document.querySelector('h1').textContent =
    sample === 'monday' ? 'Can one person make both stops?' : 'Who’s picking up this week?';
  if ($('correct'))
    $('correct').onclick = () => {
      $('note0').value = last(example.activities[0]);
      $('correct').hidden = true;
      dirty();
    };
  dirty();
}
function sample(kind) {
  const data = structuredClone(example);
  if (kind === 'monday') {
    data.activities = data.activities.slice(0, 2);
    data.activities[0].notes.at(-1)[1] = 'Pickup at 16:00 as usual. Bring your folder.';
  }
  load(data, kind);
}
function currentWeek() {
  const week = structuredClone(source);
  week.activities.forEach((a, i) => {
    const field = $('note' + i);
    const text = field.value.trim().replace(/[\r\t\n]+/g, ' ');
    field.removeAttribute('aria-invalid');
    if (text.length > 500) {
      field.setAttribute('aria-invalid', 'true');
      throw Error(
        a.name +
          ' has ' +
          text.length +
          ' characters. Shorten the notice to 500 or fewer. Your text is intact.',
      );
    }
    if (!text) a.notes = a.notes.filter((n) => n[0] !== 'club');
    else if (text !== last(a)) {
      if (a.notes.length === 16 && a.notes.some((n) => n[0] === 'club'))
        a.notes.findLast((n) => n[0] === 'club')[1] = text;
      else if (a.notes.length === 16)
        throw Error(
          a.name + ' already has 16 notes. Make room in your file before adding another.',
        );
      else a.notes.push(['club', text]);
    }
    a.adult = Number($('adult' + i).value);
  });
  return week;
}
function finish({ plan, proof, votes, url }) {
  const reads = votes.flatMap((v) => v.passes).filter((p) => !p.reused);
  const hits = votes.filter((v) => v.passes.some((r) => r.reused)).length;
  const tokens = reads.reduce((n, p) => n + p.promptTokens + p.completionTokens, 0);
  const values = [
    ['Model calls', reads.length],
    ['Reused notes', hits],
    ['Tokens', tokens],
    ['Elapsed', (proof.elapsedMs / 1000).toFixed(2) + ' s'],
  ];
  const stats = values.map(([k, v]) => '<div><b>' + v + '</b>' + k + '</div>').join('');
  const parts = plan.conflicts;
  const issue = parts[0];
  let title = plan.counts.ask
    ? 'Route check incomplete'
    : plan.counts.clock
      ? 'No travel conflicts in timed pickups'
      : 'No timed pickups';
  let body =
    plan.counts.clock +
    ' with a time · ' +
    plan.counts.ask +
    ' to check · ' +
    plan.counts.off +
    ' cancelled. Verify each decision before export.';
  if (issue) {
    const a = plan.rows.find((r) => r.id === issue.first),
      b = plan.rows.find((r) => r.id === issue.next);
    title = esc(plan.adults[a.adult]) + ' is ' + issue.short + ' min short';
    body =
      esc(a.name) +
      ' at ' +
      a.time +
      ' and ' +
      esc(b.name) +
      ' at ' +
      b.time +
      ' leave ' +
      issue.available +
      ' minutes. This trip needs ' +
      issue.required +
      '.';
    if (parts.length > 1) body += ' Open the review to see all ' + parts.length + ' conflicts.';
  } else if (
    plan.rows.length === 2 &&
    plan.rows[0].day === plan.rows[1].day &&
    plan.rows.every((r) => r.time)
  ) {
    const [a, b] = plan.rows;
    body =
      a.adult === b.adult
        ? esc(plan.adults[a.adult]) +
          ' has ' +
          Math.abs(
            Number(b.time.slice(0, 2)) * 60 +
              Number(b.time.slice(3)) -
              Number(a.time.slice(0, 2)) * 60 -
              Number(a.time.slice(3)),
          ) +
          ' minutes between stops.'
        : plan.rows
            .map((r) => esc(plan.adults[r.adult]) + ' · ' + esc(r.name) + ' at ' + r.time)
            .join(' &nbsp; / &nbsp; ');
  }
  $('out').innerHTML =
    '<div class="numbers">' +
    stats +
    '</div><div class="finding ' +
    (issue || plan.counts.ask ? 'warn' : '') +
    '"><h3>' +
    title +
    '</h3><p>' +
    body +
    '</p></div>' +
    '<p class="checked">✓ StructuredSkillExecutor · File and date checks passed</p>' +
    '<div class="row"><a id="open" class="primary" href="' +
    url +
    '">Review pickups →</a><a id="ledger" download href="' +
    url +
    '/ledger">Download ledger</a></div>';
  turn++;
  fresh = false;
  status('Run ' + turn + ' complete');
}
async function run() {
  const week = checkedWeek();
  if (!week) return;
  setBusy(true);
  $('progress').replaceChildren();
  $('out').replaceChildren();
  status('Connecting to local model…', 'busy');
  let count = 0,
    done = false;
  try {
    const resp = await fetch('/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ week, fresh: fresh || $('fresh').checked }),
    });
    if (!resp.ok) throw Error((await resp.text()).slice(0, 158));
    const stream = resp.body.pipeThrough(new TextDecoderStream()).getReader();
    let pending = '';
    while (true) {
      const next = await stream.read();
      if (next.done) break;
      pending += next.value;
      const lines = pending.split('\n');
      pending = lines.pop();
      for (const line of lines) {
        const x = JSON.parse(line);
        if (x.kind === 'error') throw Error(x.message);
        if (x.kind === 'start') status('Reading notices…', 'busy');
        if (x.kind === 'read') {
          const name = week.activities.find((a) => a.id === x.activity).name;
          const txt = x.values.length
            ? x.values.map((v) => v ?? 'unreadable').join(' → ')
            : 'No club note';
          $('progress').insertAdjacentHTML(
            'beforeend',
            '<div class="row"><b>' +
              esc(name) +
              '</b><em class="' +
              (x.hit ? 'reuse' : '') +
              '">' +
              (x.hit ? 'Reused' : x.values.length ? 'Spark' : 'Check') +
              ' · ' +
              esc(txt) +
              '</em></div>',
          );
          $('progress').scrollTop = $('progress').scrollHeight;
          count++;
          status(
            count === week.activities.length
              ? 'Checking files…'
              : count + ' of ' + week.activities.length + ' read',
            'busy',
          );
        }
        if (x.kind === 'done') {
          finish(x);
          done = true;
        }
      }
    }
    if (!done) throw Error('The run ended early. Try again.');
  } catch (e) {
    status('Review unavailable', 'warn');
    $('out').textContent = e.message;
    fresh = true;
  } finally {
    setBusy(false);
  }
}
$('cards').addEventListener('input', dirty);
$('run').onclick = run;
$('monday').onclick = () => sample('monday');
$('full').onclick = () => sample('full');
$('load').onclick = () => $('file').click();
$('file').onchange = async () => {
  const file = $('file').files[0];
  if (!file) return;
  setBusy(true);
  $('out').replaceChildren();
  try {
    if (file.size > 800000) throw Error('The limit is 800 KB.');
    load(JSON.parse(await file.text()), 'user');
  } catch (error) {
    status('Cannot read this week', 'warn');
    $('progress').replaceChildren();
    $('out').textContent =
      'The file was not loaded. Your previous week is still open. ' +
      (error instanceof SyntaxError || error instanceof TypeError
        ? 'Check the JSON format.'
        : error.message);
  } finally {
    $('file').value = '';
    setBusy(false);
    checkedWeek();
  }
};
$('save').onclick = () => {
  const data = checkedWeek();
  if (!data) return;
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2) + '\n'], { type: 'application/json' }),
  );
  const a = document.createElement('a');
  a.href = url;
  a.download = 'after-class-week.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 3000);
};
setBusy(true);
fetch('/example.json')
  .then((r) => r.json())
  .then((x) => {
    example = x;
    sample('monday');
    setBusy(false);
  })
  .catch(() => status('Sample unavailable', 'warn'));
