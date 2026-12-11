"""Multi-task, evidence-gated review. All model judgments remain untrusted candidates."""
from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime, timezone, timedelta
import hashlib
import json
import re
import unicodedata

from . import review_prompts as prompts
from .deepseek import chat_completion
from .temporal_guard import interval

MODEL = 'deepseek-flash'
SHANGHAI = timezone(timedelta(hours=8))  # Current Asia/Shanghai; works on Windows without tzdata.
ROLES = {'template', 'applicant', 'profile', 'signature', 'introducer', 'resolution', 'interview', 'approval', 'mixed', 'unknown'}
NAMES = {'timeline': '时间与流程核查', 'theory': '20项理论完整性与准确性筛查', 'facts': '引文与事实核查',
         'ocr': 'OCR文字检查', 'writing': '文字表达检查'}
SOURCE = 'https://www.12371.cn/2022/10/26/ARTI1666788342244946.shtml'
OATH_SOURCE = 'https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/jjyzt_2022/2022_zt17/tt/202210/t20221027_672601.html'


def normalized(text: str) -> str:
    # Layout normalization only: never replace substantive characters or digits.
    text = re.sub(r'--- (?:原)?PDF第[^\n]+---', '', text)
    return ''.join(c for c in unicodedata.normalize('NFKC', text) if c.isalnum())


def make_blocks(text: str, limit: int = 1400) -> list[dict]:
    blocks, page, cursor = [], '正文（无PDF页码）', 0
    for match in re.finditer(r'[^\n]*(?:\n|$)', text):
        line = match.group()
        if not line:
            continue
        marker = re.fullmatch(r'--- ((?:原)?PDF第[^\n]+?) ---\s*', line)
        if marker:
            page = marker[1]
        for offset in range(0, len(line), limit):
            piece = line[offset:offset+limit]
            start = match.start() + offset
            if blocks and blocks[-1]['page'] == page and len(blocks[-1]['text']) + len(piece) <= limit:
                blocks[-1]['text'] += piece
                blocks[-1]['end'] = start + len(piece)
            else:
                blocks.append({'id': f'B{len(blocks)+1:04}', 'page': page, 'start': start,
                               'end': start+len(piece), 'text': piece, 'role': 'unknown'})
            cursor = start + len(piece)
    if cursor != len(text) or ''.join(b['text'] for b in blocks) != text:
        raise ValueError('文本分块完整性校验失败')
    return blocks


def batches(items: list[dict], limit: int = 11000):
    current, size = [], 0
    for item in items:
        length = len(json.dumps(item, ensure_ascii=False))
        if current and size + length > limit:
            yield current
            current, size = [], 0
        current.append(item)
        size += length
    if current:
        yield current


def parse_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith('```'):
        raw = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw)
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError('非JSON对象')
    return value


async def ask(instruction: str, data: dict, *, api_key: str, base_url: str) -> dict:
    response = await asyncio.wait_for(chat_completion(
        [{'role': 'system', 'content': prompts.COMMON + '\n' + instruction},
         {'role': 'user', 'content': json.dumps(data, ensure_ascii=False)}],
        model=MODEL, api_key=api_key, base_url=base_url, workload='review',
        feature='党员材料分项审核',
        thinking='disabled', temperature=0, max_tokens=5000,
    ), timeout=210)
    return parse_json(response)


def standards(theory_points: list[dict]) -> dict:
    refs = {f'S{i+1:02}': {'id': f'S{i+1:02}', 'title': p['name'], 'text': p['standard'],
                          'verified': False, 'url': '', 'version': '项目审核标准', 'source_label': '审核标准'}
            for i, p in enumerate(theory_points)}
    # These entries are direct or tightly scoped excerpts from the 2022 Party Constitution.
    for key in ('S01', 'S02', 'S03', 'S04', 'S05', 'S11', 'S12', 'S13', 'S14', 'S16', 'S19', 'S20'):
        if key in refs:
            refs[key].update(verified=True, url=SOURCE, version='2022-10-22', source_label='党章原文')
    refs['OATH'] = {'id': 'OATH', 'title': '2022年党章第六条入党誓词', 'verified': True,
                    'url': OATH_SOURCE, 'version': '2022-10-22',
                    'text': '我志愿加入中国共产党，拥护党的纲领，遵守党的章程，履行党员义务，执行党的决定，严守党的纪律，保守党的秘密，对党忠诚，积极工作，为共产主义奋斗终身，随时准备为党和人民牺牲一切，永不叛党。'}
    refs['MEMBER'] = {'id': 'MEMBER', 'title': '2022年党章第二条党员表述', 'verified': True,
                      'url': OATH_SOURCE, 'version': '2022-10-22',
                      'text': '中国共产党党员是中国工人阶级的有共产主义觉悟的先锋战士。'}
    return refs


def scope_for(ids, lookup: dict) -> tuple[str, str]:
    if not isinstance(ids, list) or not 1 <= len(ids) <= 4 or len(set(ids)) != len(ids):
        raise ValueError('引用块数量无效')
    positions = [list(lookup).index(i) for i in ids if isinstance(i, str) and i in lookup]
    if len(positions) != len(ids) or positions != list(range(positions[0], positions[0]+len(ids))):
        raise ValueError('引用块不连续或不存在')
    numbers = [int(i[1:]) for i in ids]
    if numbers != list(range(numbers[0], numbers[0]+len(numbers))):
        raise ValueError('引用跨越被省略的原文区域')
    selected = [lookup[i] for i in ids]
    return ''.join(b['text'] for b in selected), ' / '.join(dict.fromkeys(b['page'] for b in selected))


def evidence(quote, scope: str) -> bool:
    return isinstance(quote, str) and len(normalized(quote)) >= 4 and normalized(quote) in normalized(scope)


def target_unit(scope: str, quote: str) -> str:
    """Use the target sentence, not another definition elsewhere in the same block."""
    scope = re.sub(r'\n*--- (?:原)?PDF第[^\n]+---\s*', '', scope)
    units = re.split(r'(?<=[。！？])|\n\s*\n', scope)
    lengths = [len(normalized(unit)) for unit in units]
    start = normalized(scope).find(normalized(quote))
    end = start + len(normalized(quote))
    selected, cursor = [], 0
    for unit, size in zip(units, lengths):
        if cursor < end and cursor+size > start:
            selected.append(unit)
        cursor += size
    return ''.join(selected)


def validate_candidate(candidate: dict, task: str, lookup: dict, refs: dict, *, is_ocr: bool):
    """Return (finding, rejection). No raw model explanations are published."""
    if not isinstance(candidate, dict):
        raise ValueError('候选格式无效')
    scope, location = scope_for(candidate.get('block_ids'), lookup)
    quote = candidate.get('quote')
    if not evidence(quote, scope):
        raise ValueError('原文证据不可定位')
    kind = candidate.get('kind')
    if kind not in {'missing', 'wording', 'factual', 'ocr', 'style'}:
        raise ValueError('候选类型无效')
    # Prevent task and category hopping, especially dates sneaking into content failures.
    if task == 'writing':
        kind = 'style'
    elif kind == 'style':
        return None, '非写作任务不得重复写作建议'
    if all(lookup[i]['role'] == 'template' for i in candidate['block_ids']):
        return None, '印刷模板不作为本人正文错误'
    expression = candidate.get('expression')
    term = candidate.get('term', '')
    if not isinstance(term, str):
        raise ValueError('缺失项格式无效')
    if kind == 'missing':
        if expression not in {'partial', 'complete', 'quotation'}:
            return None, '仅点名不触发完整性核查'
        if not term.strip():
            raise ValueError('未提供具体缺失项')
        if normalized(term) in normalized(target_unit(scope, quote)):
            return None, '声称缺失的内容已在目标原文语段中出现'
    basis = refs.get(candidate.get('basis_id', ''), {})
    basis_quote = candidate.get('basis_quote', '')
    basis_valid = evidence(basis_quote, basis.get('text', ''))
    if kind == 'missing' and (not basis_valid or normalized(term) not in normalized(basis_quote)):
        raise ValueError('缺失项未被所引依据支持')
    replacement = candidate.get('replacement', '')
    if not isinstance(replacement, str):
        raise ValueError('替换文本无效')
    if replacement and not (basis_valid and normalized(replacement) in normalized(basis['text'])):
        replacement = ''
    theory_screening = task == 'theory' and kind in {'missing', 'wording'} and re.fullmatch(r'S\d{2}', str(candidate.get('rule_id', ''))) and basis_valid
    if theory_screening and not replacement:
        replacement = basis_quote
    if basis_valid and normalized(quote) == normalized(basis_quote):
        return None, '原文与所引依据实质一致'
    target_task = 'ocr' if kind == 'ocr' else task
    state = 'suggestion' if kind == 'style' else 'pending'
    date_text = bool(re.search(r'\d{4}\s*[年./-]', quote))
    if task == 'facts' and date_text:
        return None, '日期问题只由时间流程规则判断'
    if kind not in {'ocr', 'style'} and not date_text and (theory_screening or (not is_ocr and basis_valid and basis.get('verified'))):
        state = 'eligible'  # Independent verification still required.
    if kind == 'missing':
        message = f'这句话已经展开相关理论，但缺少必要内容“{term}”'
    elif kind == 'style':
        message = str(candidate.get('summary', '这句话表达不够清楚'))[:180]
    elif kind == 'ocr':
        message = str(candidate.get('summary', '这句话识别后语义不通'))[:180]
    else:
        message = str(candidate.get('summary', '')).strip()[:180] or ('这句话与规范表述不一致' if basis_valid else '这句话存在事实或表述错误')
    digest = hashlib.sha256((normalized(quote) + '|' + normalized(term)).encode()).hexdigest()[:12]
    return {'id': digest, 'task': target_task, 'state': state, 'kind': kind,
            'block_ids': candidate['block_ids'], 'quote': quote, 'location': location,
            'message': message, 'term': term, 'replacement': replacement,
            'summary': str(candidate.get('summary', '')).strip()[:180],
            'expression': expression, 'rule_id': candidate.get('rule_id', ''), 'basis_id': basis.get('id', ''),
            'basis_quote': basis_quote if basis_valid else '', 'basis_url': basis.get('url', ''),
            'basis_title': basis.get('title', ''), 'basis_label': basis.get('source_label', '核对依据'),
            'basis_verified': bool(basis_valid and basis.get('verified'))}, None


def validate_time(claim: dict, lookup: dict, doc_type: str, *, is_ocr: bool, today: str):
    allowed = {'birth_before_event', 'publicity_start_before_end', 'decision_before_approval',
               'period_start_before_end', 'event_before_report', 'date_not_future'}
    relation = claim.get('relation')
    if relation not in allowed or (relation == 'event_before_report' and doc_type != '思想汇报'):
        return None, '不适用的时间关系'
    left, location = scope_for(claim.get('earlier_block_ids'), lookup)
    qa, qb = claim.get('earlier_quote'), claim.get('later_quote')
    a, b = claim.get('earlier_date'), claim.get('later_date')
    if not evidence(qa, left) or not isinstance(a, str) or a not in qa:
        raise ValueError('前置日期证据无效')
    if relation == 'date_not_future':
        b, qb = today, '系统当前日期'
        ids = claim['earlier_block_ids']
    else:
        right, right_location = scope_for(claim.get('later_block_ids'), lookup)
        if not evidence(qb, right) or not isinstance(b, str) or b not in qb:
            raise ValueError('后置日期证据无效')
        location += ' / ' + right_location
        ids = list(dict.fromkeys(claim['earlier_block_ids']+claim['later_block_ids']))
    alo, ahi = interval(a)
    blo, bhi = interval(b)
    if ahi <= blo:
        return None, '完整日期计算未发现倒置'
    state = 'pending' if is_ocr or alo <= bhi else 'eligible'
    message = '日期精度不足，无法确定先后' if alo <= bhi else f'时间顺序有误：{a}晚于{b}'
    quote = f'{qa}；{qb}'
    return {'id': hashlib.sha256((relation+quote).encode()).hexdigest()[:12], 'task': 'timeline',
            'state': state, 'kind': 'timeline', 'block_ids': ids, 'quote': quote, 'location': location,
            'message': message, 'relation': relation, 'basis_id': 'CALENDAR', 'basis_quote': '',
            'basis_url': '', 'basis_verified': True, 'replacement': '', 'term': ''}, None


def render_result(findings: list[dict], incomplete: list[str], rejected: list[str], doc_type: str, routes: list[dict]) -> dict:
    for finding in findings:
        if finding['state'] == 'confirmed':
            finding['message'] = finding['message'].replace('可能缺少', '缺少').replace('可能存在差异', '存在差异')
    confirmed = [f for f in findings if f['state'] == 'confirmed']
    pending = [f for f in findings if f['state'] == 'pending']
    optional = [f for f in findings if f['state'] == 'suggestion']
    def line(f):
        message = f['message']
        if f['state'] == 'confirmed':
            message = message.replace('可能缺少', '缺少').replace('可能存在差异', '存在差异')
        message = message.rstrip('。；; ')
        basis = f"{f.get('basis_label', '核对依据')}：“{f['basis_quote']}” " if f.get('basis_quote') else ''
        correction = f"建议改为：“{f['replacement'].rstrip('。')}”。" if f.get('replacement') else ''
        return f"{f['location']}：原文：“{f['quote']}” 问题：{message}。{basis}{correction}".strip()
    checks = []
    for key, name in NAMES.items():
        items = [f for f in findings if f['task'] == key]
        status = '不通过' if any(f['state'] == 'confirmed' for f in items) else '需修改' if any(f['state'] == 'pending' for f in items) else '通过'
        if key == 'writing' and items:
            status = '建议修改'
        details = [line(f) for f in items]
        if status == '通过' and any(s.startswith(name) for s in incomplete):
            status = '审核未完成'
        if key == 'ocr' and incomplete:
            details += list(dict.fromkeys(incomplete))
            status = '审核未完成'
        checks.append({'name': name, 'status': status, 'detail': f'发现{len(items)}处需要修改的内容。' if details else '未发现问题。', 'issues': details})
    overall = '不通过' if confirmed else '需修改' if pending else '审核未完成' if incomplete else '通过'
    reason = f'发现明确问题{len(confirmed)}条、文字识别或依据不足的问题{len(pending)}条、写作建议{len(optional)}条。'
    if incomplete:
        reason += '另有部分内容未能完成判断。'
    return {'overall': overall, 'overall_reason': reason, 'checks': checks,
            'suggestions': [line(f) for f in confirmed+pending+optional],
            'confirmed_findings': confirmed, 'pending_findings': pending, 'optional_suggestions': optional,
            'audit': {'version': prompts.VERSION, 'model': MODEL, 'thinking': 'disabled', 'document_type': doc_type,
                      'complete': not incomplete, 'incomplete_steps': list(dict.fromkeys(incomplete)),
                      'rejected_count': len(rejected), 'rejected_reasons': list(dict.fromkeys(rejected)),
                      'blocks': [{k: b[k] for k in ('id', 'page', 'start', 'end', 'role')} for b in routes]}}


async def review(text: str, filename: str, *, api_key: str, base_url: str, is_ocr: bool,
                 ocr_warnings: list[str], theory_standards: list[dict], search, ocr_recheck=None):
    blocks = make_blocks(text)
    lookup = {b['id']: b for b in blocks}
    refs = standards(theory_standards)
    incomplete, rejected, found, topics, dates, doc_votes = [], [], [], [], [], []
    theory_observations = []
    credentials = {'api_key': api_key, 'base_url': base_url}
    today = datetime.now(SHANGHAI).date().isoformat()
    for batch in batches(blocks):
        try:
            result = await ask(prompts.ROUTER, {'filename': filename, 'blocks': batch}, **credentials)
            mapping = result.get('blocks')
            if not isinstance(mapping, list) or {b['id'] for b in batch} != {b['id'] for b in mapping} or len(mapping) != len(batch):
                raise ValueError('文种分区遗漏文本块')
            for item in mapping:
                if item.get('role') not in ROLES:
                    raise ValueError('分区类别无效')
                role = item['role']
                body = lookup[item['id']]['text']
                # Do not let a blanket template classification hide applicant prose.
                if role == 'template':
                    if any(word in body for word in ('入党志愿\n', '入党动机', '我认为', '我的', '本人签名')):
                        role = 'mixed'
                    elif not any(word in body for word in ('申请人填写', '组织部', '誓词', '备注', '年 月 日', '年    月', '申请人姓名', '入党志愿书')):
                        role = 'unknown'
                lookup[item['id']]['role'] = role
            if result.get('document_type') in prompts.PROFILES:
                doc_votes.append(result['document_type'])
            if isinstance(result.get('topics'), list):
                topics.extend(t for t in result['topics'] if isinstance(t, str) and 1 <= len(t) <= 50)
            if isinstance(result.get('dates'), list):
                for d in result['dates']:
                    if isinstance(d, dict) and d.get('block_id') in lookup and evidence(d.get('quote'), lookup[d['block_id']]['text']) and isinstance(d.get('value'), str) and d['value'] in d['quote']:
                        dates.append(d)
        except Exception:
            incomplete.append('文种分区有步骤未完成，相关文字按未知区域保留审核。')
    doc_type = Counter(doc_votes).most_common(1)[0][0] if doc_votes else '其他材料'
    if len(set(doc_votes)) > 1:
        incomplete.append('文种判断不一致，请人工确认；未应用统一日期截止规则。')
        doc_type = '其他材料'
    profile = prompts.PROFILES[doc_type]
    if not any(b['role'] in {'applicant', 'mixed', 'unknown'} for b in blocks):
        incomplete.append('未可靠定位本人正文，不能把模板核查视为整份材料已审核。')
    topics = list(dict.fromkeys(topics))
    # Retrieve only for the applicant content topics; templates no longer consume the first slots.
    retrieval = []
    if topics:
        try:
            retrieval = await search(topics[:8])
        except Exception:
            incomplete.append('外部资料检索未完成，依赖外部事实的疑点需人工核实。')
    for i, chunk in enumerate(retrieval):
        refs[f'R{i+1}'] = {'id': f'R{i+1}', 'title': chunk.title, 'text': chunk.content[:1800],
                          'verified': False, 'url': '', 'version': '检索片段，需核验日期与适用性'}
    limiter = asyncio.Semaphore(2)
    async def run_task(task, batch):
        async with limiter:
            try:
                result = await ask(profile+'\n'+prompts.TASKS[task], {
                    'document_type': doc_type, 'is_ocr': is_ocr, 'today': today,
                    'blocks': batch, 'references': list(refs.values()) if task in {'facts', 'theory'} else [],
                }, **credentials)
                if set(result.get('reviewed_block_ids', [])) != {b['id'] for b in batch}:
                    raise ValueError('任务覆盖范围不完整')
                field = 'claims' if task == 'timeline' else 'findings'
                candidates = result.get(field)
                if not isinstance(candidates, list):
                    raise ValueError('任务输出格式错误')
                if result.get('overflow') or len(candidates) > 20:
                    incomplete.append(f'{NAMES[task]}候选数量超出本轮完整处理范围，需人工复核。')
                local_lookup = {b['id']: b for b in batch}
                if task == 'theory':
                    rows = result.get('theory_checks', [])
                    expected = {k for k in refs if re.fullmatch(r'S\d{2}', k)}
                    if not isinstance(rows, list) or len(rows) != len(expected) or {r.get('rule_id') for r in rows if isinstance(r, dict)} != expected:
                        incomplete.append(f'{NAMES[task]}未返回完整逐项清单，不能视为20项全部通过。')
                    else:
                        for row in rows:
                            try:
                                if row.get('status') not in {'未涉及', '仅点名', '已展开', '待核'}:
                                    raise ValueError('无效清单状态')
                                if row['status'] == '未涉及':
                                    if row.get('block_ids') or row.get('quote'):
                                        raise ValueError('未涉及仍引用原文')
                                else:
                                    scope, _ = scope_for(row.get('block_ids'), local_lookup)
                                    if not evidence(row.get('quote'), scope):
                                        raise ValueError('清单缺少证据')
                                theory_observations.append(row)
                            except (ValueError, TypeError, KeyError):
                                rule_id = row.get('rule_id') if isinstance(row, dict) else None
                                if isinstance(rule_id, str) and re.fullmatch(r'S\d{2}', rule_id):
                                    theory_observations.append({'rule_id': rule_id, 'status': '待核', 'block_ids': [], 'quote': ''})
                                else:
                                    incomplete.append(f'{NAMES[task]}有一项未能完成判断。')
                for candidate in candidates[:20]:
                    try:
                        item, reason = validate_time(candidate, local_lookup, doc_type, is_ocr=is_ocr, today=today) if task == 'timeline' else validate_candidate(candidate, task, local_lookup, refs, is_ocr=is_ocr)
                        if item:
                            found.append(item)
                        elif reason:
                            rejected.append(reason)
                    except (ValueError, TypeError, KeyError, AttributeError):
                        incomplete.append(f'{NAMES[task]}有候选缺少有效原文证据，未据此判错。')
            except Exception:
                incomplete.append(f'{NAMES[task]}有步骤未完成，不能视为已通过。')
    jobs = []
    for task in prompts.TASKS:
        selected = blocks if task in {'facts', 'timeline'} else [b for b in blocks if b['role'] in {'applicant', 'mixed', 'unknown'}]
        for batch in batches(selected):
            jobs.append(run_task(task, batch))
    await asyncio.gather(*jobs)
    # Same original issue cannot create duplicate failures across tasks.
    unique = {}
    for f in found:
        if f['id'] not in unique or f['task'] == 'theory':
            unique[f['id']] = f
    found = list(unique.values())
    theory_quotes = {normalized(f['quote']) for f in found if f['task'] == 'theory'}
    found = [f for f in found if not (f['task'] == 'facts' and normalized(f['quote']) in theory_quotes)]
    substantive_quotes = {normalized(f['quote']) for f in found if f['task'] != 'writing'}
    found = [f for f in found if not (f['task'] == 'writing' and normalized(f['quote']) in substantive_quotes)]
    # Verify original page imagery before confirming OCR-dependent findings.
    # A repeated reading is supporting evidence, never an independent engine vote.
    if is_ocr:
        for finding in found:
            if finding['task'] not in {'theory', 'timeline'}:
                continue
            context = [lookup[i] for i in finding['block_ids']]
            if ocr_recheck is None:
                finding['ocr_evidence'] = {'status': 'unavailable'}
                if finding['state'] == 'eligible':
                    finding['state'] = 'pending'
                continue
            try:
                check = await ocr_recheck(finding, context)
            except Exception:
                check = {'status': 'unavailable'}
            finding['ocr_evidence'] = check
            if check.get('status') != 'consistent':
                finding['state'] = 'pending'
                finding['message'] += '；该处原图复识别未能确认，暂不据此认定原件错误'

    for group in batches(found, 7000):
        try:
            context_ids = {i for f in group for i in f['block_ids']}
            result = await ask(profile+'\n'+prompts.VERIFY, {
                'candidates': group, 'is_ocr': is_ocr,
                'blocks': [b for b in blocks if b['id'] in context_ids], 'references': list(refs.values()),
            }, **credentials)
            decisions = result.get('decisions')
            if not isinstance(decisions, list) or len(decisions) != len(group) or {d['id'] for d in decisions} != {f['id'] for f in group}:
                raise ValueError('反证复核不完整')
            verdicts = {d['id']: d.get('verdict') for d in decisions}
            for f in group:
                verdict = verdicts[f['id']]
                if verdict == 'unsupported':
                    f['state'] = 'rejected'
                    rejected.append('独立复核未支持该候选')
                elif verdict == 'supported' and f['state'] == 'eligible':
                    f['state'] = 'confirmed'
                elif verdict not in {'supported', 'unsupported'}:
                    f['state'] = 'pending'
        except Exception:
            incomplete.append('候选独立复核未完整完成，未据此确认材料错误。')
    for f in found:
        if f['state'] == 'eligible':
            f['state'] = 'pending'
    found = [f for f in found if f['state'] != 'rejected']
    signature_dates = [d for d in dates if d.get('purpose') in {'本人落款', '标题日期'}]
    date_value = signature_dates[0]['value'] if len({d['value'] for d in signature_dates}) == 1 else ''
    if doc_type == '思想汇报' and not date_value:
        incomplete.append('未确定一致的思想汇报落款日期，请核对标题、正文落款和文件名；未直接认定原件漏填。')
    review_result = render_result(found, incomplete, rejected, doc_type, blocks)
    coverage = build_theory_coverage(refs, theory_observations, found, incomplete)
    review_result['theory_checks'] = coverage
    theory_check = next(c for c in review_result['checks'] if c['name'] == NAMES['theory'])
    involved = [r for r in coverage if r['status'] != '未涉及']
    # Findings already contain original text, authoritative basis and a full replacement.
    # Do not precede them with a bare "failed" row that forces readers to hunt for the reason.
    summary_rows = [r for r in involved if not r['finding_ids']]
    theory_check['issues'] = [f"{r['name']}：{r['status']}" + (f"。原文：“{r['quote']}”" if r['quote'] else '') for r in summary_rows] + theory_check['issues']
    theory_check['detail'] = f'已按20项标准逐项检查；正文涉及{len(involved)}项。仅点名不扣分，凡展开说明但内容不完整，直接判为不通过。'
    review_result['audit']['reviewed_at'] = datetime.now(SHANGHAI).isoformat()
    return {'extracted': {'document_type': doc_type, 'report_date': date_value, 'date_raw': date_value,
                          'has_date': bool(date_value), 'dates': dates, 'theory_points': topics},
            'retrieval': {'total_chunks': len(retrieval), 'sources': [
                {'source': c.source.value if hasattr(c.source, 'value') else str(c.source), 'title': c.title,
                 'url': c.url if c.url and '12371.cn/' in c.url and '?' not in c.url else None} for c in retrieval]},
            'review': review_result}


def build_theory_coverage(refs, observations, findings, incomplete):
    """Keep all project topics visible without inventing model coverage or verdicts."""
    rows = []
    for key, ref in refs.items():
        if not re.fullmatch(r'S\d{2}', key):
            continue
        seen = [r for r in observations if r['rule_id'] == key]
        issues = [f for f in findings if f['task'] == 'theory' and (f.get('rule_id') == key or f.get('basis_id') == key)]
        if any(f['state'] == 'confirmed' for f in issues):
            status = '不通过：已确认理论缺项或表述错误'
        elif issues:
            status = '不通过：该项存在需要修改的问题'
        elif not seen or any(r['status'] == '待核' for r in seen):
            status = '该项未能完成判断'
        elif any(r['status'] == '已展开' for r in seen):
            status = '表述完整，未发现问题'
        elif any(r['status'] == '仅点名' for r in seen):
            status = '仅点名，未展开说明'
        else:
            status = '未涉及'
        quote = next((f['quote'] for f in issues), '') or next((r.get('quote', '') for r in seen if r['status'] == '已展开'), '') or next((r.get('quote', '') for r in seen if r.get('quote')), '')
        rows.append({'rule_id': key, 'name': ref['title'], 'status': status, 'quote': quote,
                     'finding_ids': [f['id'] for f in issues]})
    return rows
