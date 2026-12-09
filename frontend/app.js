// 화면 (빌드 도구 없는 ES 모듈)
//   #/                    첫 화면: 파일 올리기, 지난 분석
//   #/review/<id>         분석 전 확인: 가린 건수, 미리보기, 더 가릴 낱말, 말투
//   #/result/<id>/<tone>  결과: 분석 글 + 숫자
// 대화에서 온 글은 모두 textContent 로만 넣는다 (HTML 로 해석하지 않는다).
import { attachTooltips, dailyChart, hourChart, num, peopleChart } from './charts.js';

const app = document.getElementById('app');
const TONES = { mild: ['순한맛', '다정하고 유쾌하게'], spicy: ['매운맛', '친구가 놀리듯 장난스럽게'] };
const EXCLUDED_LABEL = { file_only: '파일만 있는 메시지', sensitive_word: '민감한 낱말이 든 메시지', secret: '토큰처럼 보이는 문자열이 든 메시지', contact: '연락처가 든 메시지' };
let lastFile = null;      // 확인 화면에서 낱말을 추가해 다시 올릴 때 쓴다 (새로 고치면 사라진다)

// ── 도우미 ──────────────────────────────────────────────────────────────────
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === false || value == null) continue;
    if (key === 'class') node.className = value;
    else if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (value === true) node.setAttribute(key, '');
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child == null || child === false) continue;
    node.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return node;
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch('/api' + path, options);
  } catch (error) {
    throw new Error('서버에 연결하지 못했어요. 서버가 켜져 있는지 확인해 주세요.');
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data && data.detail;
    throw new Error(typeof detail === 'string' ? detail : '요청을 처리하지 못했어요. 잠시 뒤 다시 시도해 주세요.');
  }
  return data;
}

const postJson = (path, body) => api(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
const go = (hash) => { if (location.hash === hash) route(); else location.hash = hash; };
const period = (a) => `${a.first_day} ~ ${a.last_day}`;
const periodNode = (a) => h('span', {}, h('span', { class: 'nowrap' }, a.first_day), ' ~ ', h('span', { class: 'nowrap' }, a.last_day));

function show(...nodes) {
  document.getElementById('tip').hidden = true;
  app.replaceChildren(...nodes.filter((node) => node != null && node !== false));
  attachTooltips(app);
  window.scrollTo(0, 0);
  app.focus({ preventScroll: true });
}

function table(headers, rows, cls = '') {
  return h('div', { class: 'scroll' }, h('table', { class: cls },
    h('thead', {}, h('tr', {}, headers.map((text) => h('th', { scope: 'col' }, text)))),
    h('tbody', {}, rows.map((row) => h('tr', {}, row.map((cell) => h('td', {}, cell)))))));
}

const tiles = (items) => h('div', { class: 'tiles' }, items.map(([value, label]) => h('div', { class: 'tile' }, h('b', {}, value), h('span', {}, label))));

async function upload(file, extraWords, status) {
  status.textContent = '파일을 읽는 중이에요…';
  const form = new FormData();
  form.append('file', file, file.name);
  form.append('extra_mask_words', extraWords || '');
  const analysis = await api('/analyses', { method: 'POST', body: form });
  lastFile = file;
  return analysis;
}

// ── 첫 화면 ─────────────────────────────────────────────────────────────────
async function home() {
  const status = h('p', { class: 'status', role: 'status' });
  const input = h('input', { type: 'file', accept: '.txt,.json,text/plain,application/json', hidden: true });
  const pick = h('button', { class: 'btn', type: 'button', onclick: () => input.click() }, '파일 선택');
  const sample = h('button', { class: 'linklike', type: 'button' }, '샘플 대화로 해 보기');
  const composer = h('div', { class: 'composer' }, h('span', {}, 'txt 나 JSON 파일을 여기에 끌어다 놓으세요'), pick, input);

  const start = async (file) => {
    if (!file) return;
    pick.disabled = sample.disabled = true;
    try {
      const analysis = await upload(file, '', status);
      go(`#/review/${analysis.id}`);
    } catch (error) {
      status.textContent = error.message;
      pick.disabled = sample.disabled = false;
    }
  };
  input.addEventListener('change', () => start(input.files[0]));
  composer.addEventListener('dragover', (e) => { e.preventDefault(); composer.classList.add('over'); });
  composer.addEventListener('dragleave', () => composer.classList.remove('over'));
  composer.addEventListener('drop', (e) => { e.preventDefault(); composer.classList.remove('over'); start(e.dataTransfer.files[0]); });
  sample.addEventListener('click', async () => {
    try {
      const response = await fetch('/sample/sample_chat.txt');
      if (!response.ok) throw new Error('샘플 파일을 찾지 못했어요.');
      start(new File([await response.blob()], '샘플 수다방.txt', { type: 'text/plain' }));
    } catch (error) {
      status.textContent = error.message;
    }
  });

  const list = h('div', {}, h('p', { class: 'muted' }, '불러오는 중이에요…'));
  show(
    h('h1', {}, '채팅방 대화를 올리면 리포트를 만들어요'),
    h('div', { class: 'thread' },
      h('div', { class: 'bubble' }, '우리 방에서 ㅋㅋ를 제일 많이 치는 사람은 누굴까?'),
      h('div', { class: 'bubble mine' }, '대화 파일을 올려 주세요. 이름은 가명으로 바꿔서 분석해요.')),
    composer,
    h('div', { class: 'under' }, sample, h('a', { href: '/tools/MM_채널_내보내기_설치.html' }, '대화 파일이 없어요')),
    status,
    h('p', { class: 'muted small' }, '올린 뒤에는 무엇을 가렸는지 먼저 확인하고, 그다음에 분석을 시작해요.'),
    h('h2', {}, '지난 분석'),
    list,
  );

  try {
    const rows = await api('/analyses');
    list.replaceChildren(rows.length
      ? h('ul', { class: 'history' }, rows.map((a) => h('li', {},
          h('a', { href: `#/result/${a.id}` }, a.label),
          h('span', { class: 'muted small' }, `메시지 ${num(a.messages)}개, ${a.people}명, ${period(a)}`))))
      : h('p', { class: 'muted' }, '아직 분석한 대화가 없어요. 파일을 올리거나 샘플로 시작해 보세요.'));
  } catch (error) {
    list.replaceChildren(h('p', { class: 'notice error', role: 'alert' }, error.message));
  }
}

// ── 분석 전 확인 ────────────────────────────────────────────────────────────
async function review(id) {
  const a = await api(`/analyses/${id}`);
  if (a.status === 'ready') return go(`#/result/${id}`);
  const replaced = a.mask_report.replaced || {};
  const excluded = a.mask_report.excluded || {};
  const count = (...keys) => keys.reduce((sum, key) => sum + (replaced[key] || 0), 0);
  const status = h('p', { class: 'status', role: 'status' });

  const checks = [
    ['이름을 가명으로 (P1, P2 …)', count('full_name', 'given_name')],
    ['링크, @멘션', count('links', 'mentions')],
    ['이모지 코드 (이름이 들어 있을 수 있어요)', count('emoji_codes')],
    ['직접 추가한 낱말', count('custom')],
    ['보내지 않는 메시지: 파일만 있는 것', excluded.file_only || 0],
    ['보내지 않는 메시지: 민감한 낱말, 토큰처럼 보이는 문자열, 연락처가 든 것', (excluded.sensitive_word || 0) + (excluded.secret || 0) + (excluded.contact || 0)],
  ];

  let view = 'masked';
  const previewBox = h('div', { class: 'preview' });
  const toggle = h('div', { class: 'seg', role: 'group', 'aria-label': '미리보기 종류' });
  const drawPreview = () => {
    toggle.replaceChildren(...[['masked', '보낼 내용'], ['original', '원문']].map(([key, label]) =>
      h('button', { type: 'button', 'aria-pressed': String(view === key), onclick: () => { view = key; drawPreview(); } }, label)));
    previewBox.replaceChildren(...a.preview.lines.map((line) => h('div', { class: 'preview-row' },
      h('strong', {}, view === 'masked' ? line.who_masked : line.who),
      h('span', {}, line.excluded && h('span', { class: 'tag' }, '보내지 않음'),
        line.excluded ? EXCLUDED_LABEL[line.reason] || '보내지 않는 메시지' : line[view]))));
  };
  drawPreview();

  const words = h('input', { type: 'text', id: 'extra-words', value: (a.mask_report.extra_words || []).join(', '), placeholder: '예: 감자, 김철수' });
  const recheck = h('button', { class: 'btn ghost', type: 'button', disabled: !lastFile }, '다시 확인');
  recheck.addEventListener('click', async () => {
    recheck.disabled = true;
    try {
      const next = await upload(lastFile, words.value, status);
      await api(`/analyses/${id}`, { method: 'DELETE' }).catch(() => {});
      go(`#/review/${next.id}`);
    } catch (error) {
      status.textContent = error.message;
      recheck.disabled = false;
    }
  });

  const tone = h('div', { class: 'choices', role: 'radiogroup', 'aria-label': '말투' }, Object.entries(TONES).map(([key, [name, hint]], i) =>
    h('label', { class: 'choice' }, h('input', { type: 'radio', name: 'tone', value: key, checked: i === 0 }), h('span', {}, h('b', {}, name), hint))));

  const begin = h('button', { class: 'btn', type: 'button' }, '분석 시작');
  const cancel = h('button', { class: 'btn ghost', type: 'button' }, '취소하고 지우기');
  begin.addEventListener('click', async () => {
    const picked = tone.querySelector('input:checked').value;
    begin.disabled = cancel.disabled = true;
    status.textContent = a.narrative_mode === 'gms' ? 'AI가 글을 쓰는 중이에요. 1분쯤 걸릴 수 있어요…' : '리포트를 만드는 중이에요…';
    try {
      await postJson(`/analyses/${id}/narratives`, { tone: picked });
      go(`#/result/${id}/${picked}`);
    } catch (error) {
      status.textContent = error.message;
      begin.disabled = cancel.disabled = false;
    }
  });
  cancel.addEventListener('click', async () => {
    await api(`/analyses/${id}`, { method: 'DELETE' }).catch(() => {});
    go('#/');
  });

  show(
    h('h1', {}, '분석 전에 확인하세요'),
    h('p', { class: 'lead' }, a.narrative_mode === 'gms'
      ? `대화 전체는 저장하지 않았어요. 아래처럼 가린 내용만 AI(${a.narrative_model})로 보내요.`
      : '대화 전체는 저장하지 않았어요. 지금은 AI가 연결되어 있지 않아서, 서버 밖으로 나가는 내용이 없어요.'),
    tiles([[num(a.messages) + '개', '메시지'], [a.people + '명', '참여자'], [periodNode(a), '기간']]),
    h('p', { class: 'muted small' }, '서버에는 통계와 대표 메시지 몇십 개만 남아요. 결과 화면에서 언제든 지울 수 있어요.'),
    a.small_room && h('p', { class: 'notice' }, '참여자가 적은 방이에요. 가명으로 바꿔도 내용만 보면 누구인지 알 수 있어요.'),
    h('h2', {}, '이렇게 가렸어요'),
    h('ul', { class: 'checks' }, checks.map(([label, n]) => h('li', {}, h('span', {}, label), h('b', {}, num(n) + '건')))),
    h('h2', {}, '미리보기'),
    toggle, previewBox,
    h('h2', {}, h('label', { for: 'extra-words' }, '더 가릴 낱말')),
    h('p', { class: 'muted' }, '별명이나 방에 없는 사람 이름처럼 자동으로 가리지 못한 낱말을 쉼표로 나눠 적어 주세요.'),
    h('div', { class: 'field' }, words, recheck),
    !lastFile && h('p', { class: 'muted small' }, '낱말을 바꾸려면 첫 화면에서 파일을 다시 올려 주세요.'),
    h('h2', {}, '말투'),
    tone,
    h('div', { class: 'actions' }, begin, cancel),
    status,
  );
}

// ── 결과 ────────────────────────────────────────────────────────────────────
function reportConversation(messages, open = false) {
  if (!messages?.length) return null;
  return h('details', { class: 'report-conversation', ...(open ? { open: true } : {}) },
    h('summary', {}, '앞뒤 대화 보기'),
    h('ol', {}, messages.map((message) => h('li', {},
      h('span', { class: 'report-speaker' }, message.who), h('p', {}, message.text)))));
}

function chapterReport(c, source, numberNotice) {
  const [lead, ...moreScenes] = c.scenes;
  const awards = c.people.filter((p) => p.award && p.award_reason);
  const reactions = c.people.filter((p) => p.reaction);
  const chapter = (id, title, ...body) => h('section', { id, class: 'report-chapter' },
    h('h2', {}, title), ...body);
  return h('article', { class: 'chapter-report' },
    h('header', { class: 'report-heading' }, h('h1', {}, c.room.title), h('p', {}, c.room.summary)),
    numberNotice,
    h('nav', { class: 'report-nav', 'aria-label': '리포트 목차' },
      h('button', { type: 'button', onclick: () => document.getElementById('report-story')?.scrollIntoView({ behavior: 'smooth' }) }, '황당한 순간'),
      h('button', { type: 'button', onclick: () => document.getElementById('report-people')?.scrollIntoView({ behavior: 'smooth' }) }, '인물 열전'),
      awards.length > 0 && h('button', { type: 'button', onclick: () => document.getElementById('report-awards')?.scrollIntoView({ behavior: 'smooth' }) }, '어워즈'),
      reactions.length > 0 && h('button', { type: 'button', onclick: () => document.getElementById('report-after')?.scrollIntoView({ behavior: 'smooth' }) }, '가상 후기')),
    chapter('report-story', '1장 · 이 방에서 무슨 일이 있었냐면',
      lead ? h('article', { class: 'report-lead-scene' },
        h('h3', {}, lead.title),
        lead.setup && h('p', {}, lead.setup),
        reportConversation(lead.conversation, true) || h('blockquote', {}, lead.quote),
        h('p', {}, lead.why_fun)) : h('p', {}, c.one_liner || c.room.summary),
      moreScenes.length > 0 && h('div', { class: 'report-more' }, moreScenes.map((scene) =>
        h('article', { class: 'report-lead-scene' }, h('h3', {}, scene.title), scene.setup && h('p', {}, scene.setup),
          reportConversation(scene.conversation) || h('blockquote', {}, scene.quote), h('p', {}, scene.why_fun)))),
      c.patterns?.map((card) => h('aside', { class: 'report-pattern' },
        h('h3', {}, card.title), h('p', {}, card.observation), h('p', {}, card.pattern),
        card.evidence.map((scene) => reportConversation(scene))))),
    chapter('report-people', '2장 · 단톡방 인물 열전',
      c.people.map((p) => h('article', { class: 'report-profile' },
        h('h3', {}, p.name, h('span', {}, p.role)), h('p', {}, p.style),
        p.signature && h('blockquote', {}, p.signature),
        reportConversation(p.conversation)))),
    awards.length > 0 && chapter('report-awards', '3장 · 이 방만의 어워즈',
      h('ol', { class: 'report-awards' }, awards.map((p) => h('li', {},
        h('h3', {}, p.award), h('strong', {}, p.name), h('p', {}, p.award_reason))))),
    reactions.length > 0 && chapter('report-after', '4장 · 단톡에 올리면 생길 일',
      h('p', { class: 'muted' }, '실제 발언이 아닌 AI의 가상 반응이에요.'),
      h('div', { class: 'report-after' }, reactions.map((p) => h('div', {},
        h('span', { class: 'report-speaker' }, p.name), h('p', { class: 'bubble' }, p.reaction))))),
    c.one_liner && lead && h('p', { class: 'report-outro' }, c.one_liner),
    h('p', { class: 'source' }, source));
}

function narrativeSection(n) {
  const c = n.content;
  const checks = n.checks || {};
  const scenes = c.scenes.length > 0 && h('ul', { class: 'scenes' }, c.scenes.map((s) => h('li', {},
    h('h3', {}, s.title), h('p', { class: 'muted' }, s.why_fun), h('div', { class: 'bubbles' }, h('div', { class: 'bubble' }, s.quote)))));
  const source = n.source === 'gms'
    ? (checks.ai_scope === 'room_people_scenes'
      ? `AI(${n.model})가 방 요약과 사람별 분석을 쓰고 명장면을 골랐어요. 인용은 실제 채팅에서 가져왔어요.`
      : checks.ai_scope === 'room_and_people'
      ? `AI(${n.model})가 방 요약과 사람별 분석을 썼어요. 인용은 실제 채팅에서 가져왔어요.`
      : checks.ai_scope === 'room'
      ? `AI(${n.model})가 방 제목·요약·한 줄 평을 썼어요. 사람별 카드와 인용은 채팅 기록을 바탕으로 구성했어요.`
      : `AI(${n.model})가 쓴 글이에요. 인용문 ${num(checks.quotes_checked || 0)}개가 원문과 같은지 확인했어요.`)
    : (checks.fallback_reason
      ? 'AI가 쓴 글을 쓸 수 없어서 규칙으로 만든 글로 대신했어요.'
      : '통계와 칭호를 바탕으로 규칙으로 만든 글이에요. GMS 키를 넣으면 AI가 써요.');
  const numberNotice = (checks.unknown_numbers || []).length > 0 && h('p', { class: 'notice' },
    `이 글에는 입력에 없던 숫자가 ${checks.unknown_numbers.length}개 있어요. 수치는 아래 통계를 확인해 주세요.`);
  if (c.edition === 'chapters') return chapterReport(c, source, numberNotice);
  return h('div', {},
    h('section', { class: 'room', 'aria-label': '방 요약' },
      h('h2', {}, c.room.title),
      h('p', {}, c.room.summary),
      c.room.vibe_keywords.length > 0 && h('ul', { class: 'chips', 'aria-label': '분위기' }, c.room.vibe_keywords.map((k) => h('li', {}, k))),
      c.one_liner && h('p', { class: 'one' }, c.one_liner)),
    (checks.unknown_numbers || []).length > 0 && h('p', { class: 'notice' },
      `이 글에는 입력에 없던 숫자가 ${checks.unknown_numbers.length}개 있어요 (${checks.unknown_numbers.slice(0, 6).map(num).join(', ')}). 아래 통계와 다르면 통계가 맞아요.`),
    h('h2', {}, '사람들'),
    h('div', { class: 'people' }, c.people.map((p) => h('article', { class: 'person' },
      h('div', { class: 'name' }, p.name),
      h('h3', { class: 'sticker' }, p.role),
      h('p', {}, p.style),
      h('div', { class: 'bubbles' },
        p.signature && h('div', { class: 'bubble signature' }, p.signature),
        [...new Set(p.evidence.map((e) => e.trim()))].filter((e) => e && e !== p.signature?.trim()).map((e) => h('div', { class: 'bubble' }, e)))))),
    c.patterns?.length > 0 && h('section', { 'aria-label': '반복되는 대화 패턴' },
      h('h2', {}, '반복되는 대화 패턴'),
      h('div', { class: 'people' }, c.patterns.map((card) => h('article', { class: 'person' },
        h('h3', {}, card.title),
        h('p', {}, card.observation),
        h('p', { class: 'muted' }, card.pattern),
        h('details', {}, h('summary', {}, '근거 대화 보기'),
          card.evidence.map((scene, index) => h('div', { class: 'bubbles' },
            h('strong', {}, `장면 ${index + 1}`),
            scene.map((message) => h('div', { class: 'bubble' },
              h('strong', {}, message.who), ' ', message.text))))))))),
    scenes && h('h2', {}, '명장면'),
    scenes,
    c.declined.length > 0 && h('h2', {}, '답하지 않은 요청'),
    c.declined.length > 0 && h('ul', {}, c.declined.map((d) => h('li', {}, h('strong', {}, d.request), ' ', d.reason))),
    h('p', { class: 'source' }, source));
}

function statsSection(a) {
  const s = a.stats;
  const room = s.room;
  const badgeOf = Object.fromEntries(s.badges.map((b) => [b.name, b]));
  const silence = room.longest_silence || {};
  const silenceText = silence.minutes >= 1440 ? `${Math.floor(silence.minutes / 1440)}일 ${Math.floor((silence.minutes % 1440) / 60)}시간`
    : `${Math.floor((silence.minutes || 0) / 60)}시간 ${(silence.minutes || 0) % 60}분`;
  const busiest = room.busiest_day;
  const top = s.people.slice(0, 12);
  const names = s.people.slice(0, 8).map((p) => p.name);
  const maxFollow = Math.max(1, ...names.flatMap((b) => names.map((x) => (s.follows[b] || {})[x] || 0)));

  const heat = h('div', { class: 'scroll' }, h('table', { class: 'heat nums' },
    h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, '말한 사람 ↓ 바로 앞사람 →'), names.map((n) => h('th', { scope: 'col' }, n)))),
    h('tbody', {}, names.map((b) => h('tr', {}, h('th', { scope: 'row' }, b), names.map((x) => {
      if (x === b) return h('td', { class: 'muted' }, '–');
      const value = (s.follows[b] || {})[x] || 0;
      const cell = h('td', {}, num(value));
      cell.style.setProperty('--w', String(Math.round(6 + (40 * value) / maxFollow)));
      return cell;
    }))))));

  return h('div', { class: 'stats' },
    h('h2', {}, '숫자로 보기'),
    tiles([
      [num(room.messages), '메시지'], [room.people + '명', '참여자'], [room.active_days + '일', '대화한 날'],
      [num(room.per_active_day), '하루 평균 메시지'], [num(busiest.messages), `가장 많았던 날 (${busiest.date})`], [silenceText, '가장 길었던 침묵'],
    ]),
    h('figure', {}, h('figcaption', {}, '시간대별 메시지 수'), h('div', { class: 'chart-scroll' }, hourChart(s.hour_hist)),
      h('details', {}, h('summary', {}, '표로 보기'), table(['시각', '메시지'], s.hour_hist.map((v, i) => [`${i}시`, num(v)]).filter((_, i) => s.hour_hist[i]), 'nums'))),
    h('figure', {}, h('figcaption', {}, '날짜별 메시지 수'), h('div', { class: 'chart-scroll' }, dailyChart(s.daily)),
      h('details', {}, h('summary', {}, '표로 보기'), table(['날짜', '메시지'], s.daily.map(([d, v]) => [d, num(v)]), 'nums'))),
    h('figure', {}, h('figcaption', {}, '사람별 메시지 수'), h('div', { class: 'chart-scroll' }, peopleChart(top)),
      s.people.length > top.length && h('p', { class: 'muted small' }, `메시지가 많은 ${top.length}명만 그렸어요. 전체는 아래 표에 있어요.`)),
    h('h3', {}, '사람별 지표'),
    table(['이름', '칭호', '메시지', '비중', '평균 글자', 'ㅋㅋ 비율', '최장 ㅋ', '물음표 비율', '연타', '대화 시작', '막타', '파일', '리액션/100개'],
      s.people.map((p) => [p.name, badgeOf[p.name] ? badgeOf[p.name].title : '–', num(p.msgs), p.share_pct + '%', num(p.avg_len), p.kk_msg_pct + '%',
        num(p.longest_kk), p.question_pct + '%', num(p.msgs_per_turn), num(p.starts), num(p.closes), num(p.files), num(p.reactions_per_100)]), 'nums second-text'),
    h('p', { class: 'muted small' }, '연타: 한 번 말할 때 연달아 보낸 메시지 수. 대화 시작: 30분 넘게 조용하던 방에서 먼저 말을 꺼낸 횟수. 막타: 대화의 마지막 메시지를 남긴 횟수.'),
    h('h3', {}, '칭호의 근거'),
    table(['이름', '칭호', '근거'], s.badges.map((b) => [b.name, b.title, `${b.basis}: ${num(b.value)}`])),
    h('h3', {}, '말버릇'),
    table(['이름', '다른 사람보다 유난히 자주 쓰는 낱말'], s.people.map((p) => [p.name, p.pet_words.map((w) => w.word).join(', ') || '–'])),
    h('h3', {}, '누가 누구 다음에 말하나'),
    heat,
    h('p', { class: 'muted small' }, '같은 대화 안에서 행의 사람이 열의 사람 바로 다음에 말한 횟수예요. 말이 많은 사람끼리 숫자가 커져요.'),
    s.top_reacted.length > 0 && h('h3', {}, '리액션을 가장 많이 받은 메시지'),
    s.top_reacted.length > 0 && table(['이름', '메시지', '리액션'], s.top_reacted.slice(0, 8).map((t) => [t.name, t.text, num(t.reactions)])));
}

async function result(id, wanted) {
  const a = await api(`/analyses/${id}`);
  if (a.status !== 'ready') return go(`#/review/${id}`);
  const tone = TONES[wanted] ? wanted : (a.narratives.includes('mild') ? 'mild' : a.narratives[0]);
  const status = h('p', { class: 'status', role: 'status' });
  const holder = h('div', {}, h('p', { class: 'muted' }, '불러오는 중이에요…'));

  const toneButtons = h('div', { class: 'seg', role: 'group', 'aria-label': '말투' }, Object.entries(TONES).map(([key, [name]]) =>
    h('button', { type: 'button', 'aria-pressed': String(key === tone), onclick: () => go(`#/result/${id}/${key}`) }, name)));

  const remove = h('button', { class: 'btn danger small', type: 'button' }, '이 분석 지우기');
  const removeBox = h('div', { class: 'confirm' }, remove);
  remove.addEventListener('click', () => {
    const yes = h('button', { class: 'btn danger small', type: 'button' }, '지우기');
    const no = h('button', { class: 'btn ghost small', type: 'button' }, '취소');
    yes.addEventListener('click', async () => { await api(`/analyses/${id}`, { method: 'DELETE' }); go('#/'); });
    no.addEventListener('click', () => removeBox.replaceChildren(remove));
    removeBox.replaceChildren(h('span', {}, '통계와 분석 글이 모두 지워져요.'), yes, no);
    yes.focus();
  });

  show(
    h('div', { class: 'result-head' },
      h('div', {}, h('h1', {}, a.label), h('p', { class: 'lead' }, `${period(a)}, 메시지 ${num(a.messages)}개, ${a.people}명`)),
      toneButtons),
    status,
    holder,
    statsSection(a),
    h('h2', {}, '지우기'),
    removeBox,
  );

  try {
    let narrative;
    if (a.narratives.includes(tone)) {
      narrative = await api(`/analyses/${id}/narratives/${tone}`);
    } else {
      status.textContent = a.narrative_mode === 'gms' ? `${TONES[tone][0]} 글을 AI가 쓰는 중이에요. 1분쯤 걸릴 수 있어요…` : `${TONES[tone][0]} 글을 만드는 중이에요…`;
      narrative = await postJson(`/analyses/${id}/narratives`, { tone });
      status.textContent = '';
    }
    holder.replaceChildren(narrativeSection(narrative));
  } catch (error) {
    status.textContent = '';
    holder.replaceChildren(h('p', { class: 'notice error', role: 'alert' }, error.message));
  }
}

// ── 주소에 따라 화면 고르기 ─────────────────────────────────────────────────
async function route() {
  const [, name, id, extra] = location.hash.replace(/^#/, '').split('/');
  try {
    if (name === 'review' && id) await review(id);
    else if (name === 'result' && id) await result(id, extra);
    else await home();
  } catch (error) {
    show(h('h1', {}, '화면을 열지 못했어요'), h('p', { class: 'notice error', role: 'alert' }, error.message),
      h('div', { class: 'actions' }, h('a', { class: 'btn', href: '#/' }, '첫 화면으로')));
  }
}

window.addEventListener('hashchange', route);
route();
