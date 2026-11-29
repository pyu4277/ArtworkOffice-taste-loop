"""Compile reviewed writing rules without reading or modifying project files."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import re


# The browser receives this exact table, including ambiguous legacy ages.
BANDS = (
    ('early_child_g3', '유아~초3', ('age_4_7', 'el_1_3')),
    ('elementary_g4_g6', '초4~초6', ('el_4_6',)),
    ('middle_g1_g3', '중1~중3', ('mid',)),
    ('high_g1_g3', '고1~고3', ('high',)),
    ('adult_nonmajor', '성인 비전공자', ()),
    ('adult_major', '성인 전공자', ()),
)
BAND_IDS = tuple(row[0] for row in BANDS)
MINIMUM = ('P1.3.terms', 'P1.2.delivery', 'P1.2.form', 'P1.1.formality')
CONTEXT = ('style', 'reference', 'note')
SELECTION = {'audience_band', 'delivery_other', 'language', 'dimensions'}
LENS = {'id': 'open_examples_v1', 'instruction': '예시가 대표하는 목적과 범위를 먼저 해석한다. 명시된 닫힌 목록, 정확한 형식·수치·순서, 행동 허락의 경계는 그대로 지킨다. 해석을 넓혀도 작업 범위나 허락을 확대하지 않는다.'}


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def json_sha(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def fail(path, message):
    raise ValueError(f'{path}: {message}')


def nonblank(value, path):
    if not isinstance(value, str) or not value.strip():
        fail(path, 'expected nonblank text')
    return value


def mapping(value, path):
    if not isinstance(value, dict):
        fail(path, 'expected an object')
    return value


def known_keys(values, allowed, path):
    for key in mapping(values, path):
        if key not in allowed:
            fail(f'{path}.{key}', 'unknown field')


def audience_band_options():
    return [dict(id=key, label=label, legacy_ages=list(ages)) for key, label, ages in BANDS]


def infer_audience_band(dimensions):
    ages = dimensions.get('audience_age', [])
    ages = ages if isinstance(ages, list) else [ages]
    primary = dimensions.get('audience_age_primary')
    if primary is not None:
        if primary not in ages:
            fail('dimensions.audience_age_primary', 'not among selected ages')
        ages = [primary]
    if ages:
        return next((band for band, _, matches in BANDS if all(a in matches for a in ages)), None)
    return None


def document_rows(rows):
    """Return copies with deterministic legacy IDs; persist them on the next save."""
    names = Counter(row.get('document') for row in rows)
    result, ids = [], set()
    for i, row in enumerate(rows):
        if 'document_id' in row:
            key = nonblank(row['document_id'], f'document_styles[{i}].document_id')
        else:
            name = nonblank(row.get('document'), f'document_styles[{i}].document')
            if names[name] != 1:
                fail(f'document_styles[{i}].document', 'ambiguous legacy name')
            key = 'doc-' + hashlib.sha256(name.encode()).hexdigest()
        if key in ids:
            fail(f'document_styles[{i}].document_id', 'duplicate document ID')
        ids.add(key)
        result.append(dict(deepcopy(row), document_id=key))
    return result


def project_selection(answers, questions, matches):
    """Resolve visible project choices with the plan's existing learned-value semantics."""
    from answers_to_plan import answer_value
    import structure
    dims = answers.get('dimensions', {})
    result = {'dimensions': {k: deepcopy(v) for k, v in dims.items()
                             if k.startswith('audience_') and v not in (None, '', [])},
              'language': {}, 'skipped': [], 'reader': answers.get('reader', '')}
    for key in ('audience_band', 'delivery_other'):
        if key in answers:
            result[key] = answers[key]
    for aspect in questions['aspects']:
        key = aspect['id']
        answer = answers.get('aspects', {}).get(key, {})
        if not key.startswith('P1.') or not answer.get('choice'):
            continue
        if answer['choice'] == 'skip':
            result['skipped'].append(key)
            continue
        value = answer_value(answer, aspect, (matches.get(key) or {}).get('value'), dims, structure)
        if value not in (None, '', []):
            result['language'][key] = deepcopy(value)
    return result


def overlay(target, source, origin):
    for group in ('language', 'dimensions'):
        for key, val in mapping(source.get(group, {}), f'{origin}.{group}').items():
            if val in (None, '', []):
                fail(f'{origin}.{group}.{key}', 'remove the key to inherit')
            target[group][key] = deepcopy(val)
            target['origins'][f'{group}.{key}'] = origin
    for key in ('audience_band', 'delivery_other'):
        if key in source:
            target[key] = nonblank(source[key], f'{origin}.{key}')
            target['origins'][key] = origin


def merge_document_selection(project, row, bindings=()):
    """Merge only the contiguous suffix of bindings for this document, oldest first."""
    doc = nonblank(row.get('document_id'), 'document_id')
    inherit = row.get('inherit_project', row.get('style') == '공통 양식 따르기'
                      or row.get('scope') in ('common', 'project'))
    if type(inherit) is not bool:
        fail('inherit_project', 'expected boolean')
    result = dict(document_id=doc, dimensions={}, language={}, origins={}, skipped=[])
    if inherit:
        overlay(result, project, 'project')
        result['skipped'] = list(project.get('skipped', []))
    overlay(result, row, f'document[{doc}]')
    result['reader'] = row.get('reader') or (project.get('reader', '') if inherit else '')
    result['style_context'] = {k: row.get(k, '') for k in CONTEXT}
    suffix = []
    for binding in reversed(tuple(bindings)):
        if binding['document_id'] != doc:
            break
        suffix.append(binding)
    for i, binding in enumerate(reversed(suffix)):
        overrides = binding.get('overrides', {})
        origin = f'bindings[{i}].overrides'
        known_keys(overrides, SELECTION, origin)
        overlay(result, overrides, origin)
    return result


@dataclass(frozen=True)
class Catalog:
    ruleset: dict
    aspects: dict
    dimensions: dict
    locks: list
    enforced_choices: dict


def index_rows(rows, path):
    result = {}
    for i, row in enumerate(rows):
        key = nonblank(mapping(row, f'{path}[{i}]').get('id'), f'{path}[{i}].id')
        if key in result:
            fail(f'{path}[{i}].id', f'duplicate {key}')
        result[key] = row
    return result


def rule_catalog(ruleset, questions, dimensions, *, enforced_choices=None):
    """Pass active higher-level constraints as aspect IDs mapped to allowed option IDs."""
    aspects = index_rows([a for a in questions['aspects'] if a['id'].startswith('P1.')], 'aspects')
    dims = index_rows([d for d in dimensions['dimensions'] if d['id'].startswith('audience_')], 'dimensions')
    catalog = Catalog(deepcopy(ruleset), deepcopy(aspects), deepcopy(dims),
                      deepcopy(questions.get('cross_locks', [])), deepcopy(enforced_choices or {}))
    validate_catalog(catalog)
    return catalog


def options(definition):
    return definition.get('options', definition.get('values', []))


def normalized(definition, value, path, preserve_order=False):
    order = [o['id'] for o in options(definition)]
    multi = definition['type'] == 'multi'
    if multi and not isinstance(value, list):
        # Old interviews also stored single answers for axes that are now multi-select.
        if isinstance(value, str):
            value = [value]
        else:
            fail(path, 'expected a list')
    values = value if multi else [value]
    if not values or any(not isinstance(v, str) or v not in order or v == 'mixed' for v in values):
        fail(path, f'unknown or unresolved selection {value!r}')
    if len(set(values)) != len(values):
        fail(path, 'duplicate selection')
    if len(values) > 1 and any(o.get('solo') and o['id'] in values for o in options(definition)):
        fail(path, 'exclusive option combined with another')
    if not multi:
        return values[0]
    return list(values) if preserve_order else sorted(values, key=order.index)


def validate_selection(sel, catalog, path):
    def location(group, key):
        field = f'{group}.{key}'
        return f"{sel.get('origins', {}).get(field, path)}.{field}"
    if 'audience_band' in sel and sel['audience_band'] not in BAND_IDS:
        fail(f'{path}.audience_band', 'unknown audience band')
    if 'delivery_other' in sel:
        nonblank(sel['delivery_other'], f'{path}.delivery_other')
    choices = {}
    for k, v in mapping(sel.get('language', {}), f'{path}.language').items():
        if k not in catalog.aspects:
            fail(location('language', k), 'unknown aspect')
        choices[k] = normalized(catalog.aspects[k], v, location('language', k))
    dims = {}
    for k, v in mapping(sel.get('dimensions', {}), f'{path}.dimensions').items():
        loc = location('dimensions', k)
        if k in catalog.dimensions:
            dims[k] = normalized(catalog.dimensions[k], v, loc, k == 'audience_age')
        elif k.endswith('_other') and any(o.get('free') for o in options(catalog.dimensions.get(k[:-6], {}))):
            dims[k] = nonblank(v, loc)
        elif k.endswith('_primary') and catalog.dimensions.get(k[:-8], {}).get('primary'):
            dims[k] = nonblank(v, loc)
        else:
            fail(loc, 'unknown dimension')
    infer_audience_band(dims)
    return choices, dims


def conditions(rule):
    when = rule['when']
    if 'band' in when:
        yield ('band', '', when['band'])
    for group in ('choices', 'dimensions'):
        for key, val in when.get(group, {}).items():
            yield (group, key, val)


def required_conditions(catalog):
    yield from (('band', '', band) for band in BAND_IDS)
    for group, definitions in [('choices', catalog.aspects), ('dimensions', catalog.dimensions)]:
        for key, definition in definitions.items():
            for opt in options(definition):
                if opt['id'] != 'mixed':
                    yield (group, key, opt['id'])


def validate_catalog(catalog):
    data = catalog.ruleset
    if type(data.get('schema')) is not int or data['schema'] != 1 or data.get('example_lens') != LENS:
        fail('ruleset', 'invalid schema or example policy')
    nonblank(data.get('version'), 'ruleset.version')
    for key in MINIMUM:
        if key not in catalog.aspects:
            fail(f'aspects.{key}', 'missing required interview aspect')
    for key, definition in {**catalog.aspects, **catalog.dimensions}.items():
        index_rows(options(definition), f'{key}.options')
    defaults = data.get('defaults')
    known_keys(defaults, SELECTION, 'ruleset.defaults')
    validate_selection(defaults, catalog, 'ruleset.defaults')
    if not isinstance(data.get('rules'), list):
        fail('ruleset.rules', 'expected a list')
    known = set(required_conditions(catalog))
    for key, values in catalog.enforced_choices.items():
        if (not isinstance(values, (list, tuple)) or not values
                or any(('choices', key, value) not in known for value in values)):
            fail(f'enforced_choices.{key}', 'unknown or empty constraint')
    covered = set()
    for key, rule in index_rows(data['rules'], 'rules').items():
        path = f'rules[{key}]'
        when = rule.get('when')
        known_keys(when, {'band', 'choices', 'dimensions'}, path + '.when')
        for group in ('choices', 'dimensions'):
            mapping(when.get(group, {}), f'{path}.when.{group}')
        terms = list(conditions(rule))
        if not terms or any(not isinstance(v, str) or (g, k, v) not in known for g, k, v in terms):
            fail(path + '.when', 'empty or unknown condition')
        if type(rule.get('order')) is not int:
            fail(path + '.order', 'expected integer')
        for field in ('write', 'check'):
            lines = rule.get(field)
            if not isinstance(lines, list) or not lines:
                fail(f'{path}.{field}', 'expected nonempty lines')
            for i, line in enumerate(lines):
                nonblank(line, f'{path}.{field}[{i}]')
        nonblank(rule.get('source'), path + '.source')
        # Every independently selectable option must work in isolation.
        if len(terms) == 1:
            covered.update(terms)
    if known - covered:
        fail('ruleset.rules', f'missing coverage for {sorted(known - covered)}')


@dataclass(frozen=True)
class ReviewedAcceptance:
    version: str
    rules_sha256: str
    preview_sha256: str
    decision_sha256: str
    decision_ref: str


@dataclass(frozen=True)
class TestAcceptance(ReviewedAcceptance):
    """Synthetic receipts can be consumed only by the test compiler."""


def verify_acceptance(record, catalog, preview_bytes, decision_bytes, *, decision_ref,
                      approved_record_hashes=(), test_only=False):
    """The private loader supplies trusted receipt hashes independently of the submitted record."""
    receipt_type = TestAcceptance if test_only else ReviewedAcceptance
    nonblank(decision_ref, 'acceptance.decision_ref')
    if not preview_bytes or not decision_bytes:
        fail('acceptance', 'missing preview or decision evidence')
    expected = receipt_type(catalog.ruleset['version'], json_sha(catalog.ruleset),
                            hashlib.sha256(preview_bytes).hexdigest(),
                            hashlib.sha256(decision_bytes).hexdigest(), decision_ref)
    for field, value in vars(expected).items():
        if mapping(record, 'acceptance').get(field) != value:
            fail('acceptance.' + field, 'evidence mismatch')
    if not test_only and (decision_ref.startswith('test:') or json_sha(record) not in approved_record_hashes):
        fail('acceptance', 'unreviewed or test evidence is ineligible for production')
    return expected


def selected_terms(band, choices, dims, catalog):
    result = {('band', '', band)}
    for group, values in [('choices', choices), ('dimensions', dims)]:
        for k, value in values.items():
            if group == 'dimensions' and k not in catalog.dimensions:
                continue
            result.update((group, k, v) for v in (value if isinstance(value, list) else [value]))
    return result


def _compile(binding, package_id, effective, catalog, acceptance, receipt_type):
    doc = nonblank(binding.get('document_id'), 'binding.document_id')
    nonblank(package_id, 'package_id')
    if effective.get('document_id') != doc:
        fail('binding.document_id', 'effective selections belong to a different document')
    validate_catalog(catalog)
    digest = json_sha(catalog.ruleset)
    if (type(acceptance) is not receipt_type or acceptance.rules_sha256 != digest
            or acceptance.version != catalog.ruleset['version']):
        fail('acceptance', 'missing, stale or wrong receipt type')
    for field in ('preview_sha256', 'decision_sha256'):
        if not re.fullmatch('[a-f0-9]{64}', getattr(acceptance, field)):
            fail('acceptance.' + field, 'invalid SHA-256')
    nonblank(acceptance.decision_ref, 'acceptance.decision_ref')
    if receipt_type is ReviewedAcceptance and acceptance.decision_ref.startswith('test:'):
        fail('acceptance', 'test evidence is ineligible for production')
    sel = deepcopy(effective)
    overrides = binding.get('overrides', {})
    known_keys(overrides, SELECTION, 'binding.overrides')
    overlay(sel, overrides, 'binding.overrides')
    defaults = deepcopy(catalog.ruleset['defaults'])
    for key in sel.get('skipped', []):
        defaults.get('language', {}).pop(key, None)
    # A legacy age match constitutes a selection before defaults are considered.
    if 'audience_band' not in sel:
        inferred = infer_audience_band(sel['dimensions'])
        if inferred:
            sel['audience_band'] = inferred
        elif any(k.startswith('audience_age') for k in sel['dimensions']):
            defaults.pop('audience_band', None)
    merged = dict(dimensions={}, language={}, origins={})
    overlay(merged, defaults, 'ruleset.defaults')
    overlay(merged, sel, 'effective')
    merged['origins'].update(sel.get('origins', {}))
    choices, dims = validate_selection(merged, catalog, doc)
    band = merged.get('audience_band')
    if band is None:
        fail(doc + '.audience_band', 'select an audience band for this document')
    for key in MINIMUM:
        if key not in choices:
            fail(f'{doc}.language.{key}', 'missing minimum writing selection')
    for key, allowed in catalog.enforced_choices.items():
        if key in choices:
            values = choices[key] if isinstance(choices[key], list) else [choices[key]]
            if any(value not in allowed for value in values):
                fail(f"{merged['origins'].get('language.' + key)}.language.{key}",
                     'conflicts with an active higher-level rule')
    for lock in catalog.locks:
        if all(any(v in allowed for v in (choices[k] if isinstance(choices.get(k), list) else [choices.get(k)]))
               for side in ('a', 'b') for k, allowed in lock[side].items()):
            fields = [f"{k} ({merged['origins'].get('language.' + k)})" for s in ('a', 'b') for k in lock[s]]
            fail(lock['id'], ', '.join(fields) + ': ' + lock['note'])
    selected = selected_terms(band, choices, dims, catalog)
    instructions = []
    for rule in sorted(catalog.ruleset['rules'], key=lambda r: (r['order'], r['id'])):
        if selected.issuperset(conditions(rule)):
            instructions.append(dict(rule_id=rule['id'], write=list(rule['write']), check=list(rule['check'])))
    for key in CONTEXT:
        if not isinstance(sel['style_context'].get(key), str):
            fail(f'{doc}.style_context.{key}', 'expected text')
    if not isinstance(sel['reader'], str):
        fail(f'{doc}.reader', 'expected text')
    writing = dict(schema='writing-instruction/1', document_id=doc, package_id=package_id,
                   reader=sel['reader'] or dict((k, label) for k, label, _ in BANDS)[band],
                   audience_band=band, dimensions=dims, choices=choices, style_context=deepcopy(sel['style_context']),
                   rules_version=catalog.ruleset['version'], rules_sha256=digest,
                   instructions=instructions, example_lens=dict(LENS))
    if choices['P1.2.delivery'] == 'other':
        writing['delivery_other'] = nonblank(merged.get('delivery_other'), f'{doc}.delivery_other')
    sources = sorted(k for k, origin in merged['origins'].items() if origin == 'ruleset.defaults')
    if sources:
        writing['default_sources'] = sources
    return {'writing': writing, 'writing_sha256': json_sha(writing)}


def compile_writing_instruction(binding, package_id, effective_answers, rules, acceptance):
    return _compile(binding, package_id, effective_answers, rules, acceptance, ReviewedAcceptance)


def compile_test_instruction(binding, package_id, effective_answers, rules, acceptance):
    return _compile(binding, package_id, effective_answers, rules, acceptance, TestAcceptance)
