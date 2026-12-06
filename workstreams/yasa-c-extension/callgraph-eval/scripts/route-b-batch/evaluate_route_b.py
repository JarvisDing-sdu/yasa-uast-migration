#!/usr/bin/env python3
"""Score YASA route B and CodeGraph against compiler-produced Clang direct calls.

The gold population is built from each translation unit's raw Clang JSON AST.
Offsets are mapped through the preprocessed input and compiler line markers so
system-header inline definitions are excluded. Function identity is file-aware;
when a header definition appears in several TUs, the unique name/file pair is
deduplicated. A call is resolved only to a project definition visible in the
same compiler unit, or to a unique project definition by name.
"""
import argparse
import bisect
import collections
import json
import sqlite3
from pathlib import Path


def normalize_project_file(path, root):
    if not path:
        return None
    if path == root:
        return ''
    prefix = root.rstrip('/') + '/'
    return path[len(prefix):] if path.startswith(prefix) else None


def has_body(node):
    return any(child.get('kind') == 'CompoundStmt' for child in node.get('inner') or [])


def read_line_starts(path):
    raw = path.read_bytes()
    return [0] + [i + 1 for i, byte in enumerate(raw) if byte == 10]


def origin_for(node, source_map, starts):
    offset = (node.get('range') or {}).get('begin', {}).get('offset')
    if offset is None:
        offset = (node.get('loc') or {}).get('offset')
    if offset is None:
        return None, None
    line = bisect.bisect_right(starts, offset)
    for segment in source_map:
        if segment['generatedStartLine'] <= line <= segment['generatedEndLine']:
            origin = segment['origin']
            return origin.get('file'), origin.get('line', 1) + line - segment['generatedStartLine']
    return None, None


def load_gold(units, root):
    by_name = collections.defaultdict(set)
    definition_occurrences = 0
    calls = []
    uast_function_occurrences = 0
    raw_direct_call_occurrences = 0
    uast_direct_call_occurrences = 0

    for ast_file in sorted(units.glob('*/compiler-ast.json')):
        directory = ast_file.parent
        source_map = json.loads((directory / 'source-map.json').read_text(encoding='utf-8'))
        starts = read_line_starts(directory / 'unit.i')
        ast = json.loads(ast_file.read_text(encoding='utf-8'))

        def walk(node, current=None):
            nonlocal definition_occurrences, raw_direct_call_occurrences
            if isinstance(node, list):
                for child in node:
                    walk(child, current)
                return
            if not isinstance(node, dict):
                return
            if node.get('kind') in ('FunctionDecl', 'CXXMethodDecl') and has_body(node):
                file, _ = origin_for(node, source_map, starts)
                file = normalize_project_file(file, root)
                name = node.get('name')
                if file and name:
                    definition_occurrences += 1
                    by_name[name].add(file)
                    current = (name, file)
            if node.get('kind') == 'CallExpr' and current:
                referenced = []
                def find_decl(child):
                    if referenced or not isinstance(child, dict):
                        return
                    if child.get('kind') == 'DeclRefExpr':
                        decl = child.get('referencedDecl')
                        if decl and decl.get('kind') in (
                            'FunctionDecl', 'CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl'
                        ):
                            referenced.append(decl.get('name'))
                            return
                    for nested in child.get('inner') or []:
                        find_decl(nested)
                find_decl(node)
                if referenced:
                    raw_direct_call_occurrences += 1
                    calls.append((current[0], referenced[0], current[1]))
            for child in node.get('inner') or []:
                walk(child, current)
        walk(ast)

    truth = set()
    unresolved_targets = collections.Counter()
    ambiguous_targets = collections.Counter()
    for caller, target, caller_file in calls:
        files = by_name.get(target, set())
        if len(files) == 1:
            target_file = next(iter(files))
            truth.add((f'{caller_file}::{caller}', f'{target_file}::{target}'))
        elif caller_file in files:
            truth.add((f'{caller_file}::{caller}', f'{caller_file}::{target}'))
        elif files:
            ambiguous_targets[target] += 1
        else:
            unresolved_targets[target] += 1

    for uast_file in sorted(units.glob('*/uast.json')):
        uast = json.loads(uast_file.read_text(encoding='utf-8'))
        def walk_uast(node):
            nonlocal uast_function_occurrences, uast_direct_call_occurrences
            if isinstance(node, list):
                for child in node:
                    walk_uast(child)
                return
            if not isinstance(node, dict):
                return
            node_type = node.get('type')
            if node_type == 'FunctionDefinition':
                source = ((node.get('_meta') or {}).get('originalLocation') or {}).get('sourcefile')
                if normalize_project_file(source, root):
                    uast_function_occurrences += 1
            elif node_type == 'CallExpression':
                callee = node.get('callee') or {}
                symbol = (callee.get('_meta') or {}).get('cFamilySymbol') or {}
                if symbol.get('kind') == 'function':
                    uast_direct_call_occurrences += 1
            for child in node.values():
                walk_uast(child)
        walk_uast(uast)

    return {
        'by_name': by_name,
        'definition_occurrences': definition_occurrences,
        'uast_function_occurrences': uast_function_occurrences,
        'raw_direct_call_occurrences': raw_direct_call_occurrences,
        'uast_direct_call_occurrences': uast_direct_call_occurrences,
        'truth': truth,
        'unresolved_targets': unresolved_targets,
        'ambiguous_targets': ambiguous_targets,
    }


def score(predicted, truth):
    tp = len(predicted & truth)
    fp = len(predicted - truth)
    fn = len(truth - predicted)
    return {
        'tp': tp,
        'fp': fp,
        'fn': fn,
        'precision': tp / (tp + fp) if tp + fp else None,
        'recall': tp / (tp + fn) if tp + fn else None,
        'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        'false_positives': sorted(predicted - truth),
        'false_negatives': sorted(truth - predicted),
    }


def load_yasa(graph_file, root, names):
    document = json.loads(graph_file.read_text(encoding='utf-8'))
    node_names = {}
    pairs = set()
    node_count = 0
    edge_count = 0
    for domain in document.get('domains', []):
        graph = domain.get('graph') or {}
        node_count += len(graph.get('nodes') or {})
        edge_count += len(graph.get('edges') or {})
        for key, node in (graph.get('nodes') or {}).items():
            definition = node.get('funcDef')
            if not isinstance(definition, dict):
                continue
            file = normalize_project_file((definition.get('loc') or {}).get('sourcefile'), root)
            name = definition.get('name')
            if file and name in names:
                node_names[key] = f'{file}::{name}'
        for edge in (graph.get('edges') or {}).values():
            caller = node_names.get(edge.get('sourceNodeId'))
            target = node_names.get(edge.get('targetNodeId'))
            if caller and target:
                pairs.add((caller, target))
    return {'nodes': node_count, 'edges': edge_count, 'pairs': pairs}


def load_codegraph(db_file, by_name):
    db = sqlite3.connect(str(db_file))
    db.row_factory = sqlite3.Row
    nodes = {
        row['id']: row
        for row in db.execute(
            "SELECT id, name, file_path, kind FROM nodes WHERE kind IN ('function', 'method')"
        )
    }
    pairs = set()
    raw_edges = 0
    for edge in db.execute("SELECT source, target FROM edges WHERE kind = 'calls'"):
        raw_edges += 1
        source = nodes.get(edge['source'])
        target = nodes.get(edge['target'])
        if not source or not target:
            continue
        caller, callee = source['name'], target['name']
        if caller not in by_name or callee not in by_name:
            continue
        if source['file_path'] in by_name[caller] and target['file_path'] in by_name[callee]:
            pairs.add((f"{source['file_path']}::{caller}", f"{target['file_path']}::{callee}"))
    db.close()
    return {'nodes': len(nodes), 'raw_call_edges': raw_edges, 'pairs': pairs}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--codegraph', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()

    root = args.root.rstrip('/')
    units = Path(args.report) / 'units'
    gold = load_gold(units, root)
    names = set(gold['by_name'])
    yasa = load_yasa(Path(args.report) / 'callgraph.json', root, names)
    codegraph = load_codegraph(Path(args.codegraph), gold['by_name'])
    truth = gold['truth']

    result = {
        'benchmark': {
            'root': root,
            'translation_units': len(list(units.glob('*/compiler-ast.json'))),
            'phase_timings_ms': json.loads((Path(args.report) / 'phase-timings.json').read_text(encoding='utf-8')),
            'function_names': len(names),
            'function_definition_occurrences': gold['definition_occurrences'],
            'uast_function_occurrences': gold['uast_function_occurrences'],
            'raw_direct_call_occurrences': gold['raw_direct_call_occurrences'],
            'uast_direct_call_occurrences': gold['uast_direct_call_occurrences'],
            'function_definition_retention': (
                gold['uast_function_occurrences'] / gold['definition_occurrences']
                if gold['definition_occurrences'] else None
            ),
            'direct_call_retention': (
                gold['uast_direct_call_occurrences'] / gold['raw_direct_call_occurrences']
                if gold['raw_direct_call_occurrences'] else None
            ),
            'gold_project_pairs': len(truth),
            'external_or_unresolved_target_occurrences': sum(gold['unresolved_targets'].values()),
            'ambiguous_target_occurrences': sum(gold['ambiguous_targets'].values()),
        },
        'yasa': {'graph_nodes': yasa['nodes'], 'graph_edges': yasa['edges'], 'project_pairs': len(yasa['pairs']), **score(yasa['pairs'], truth)},
        'codegraph': {'function_nodes': codegraph['nodes'], 'raw_call_edges': codegraph['raw_call_edges'], 'project_pairs': len(codegraph['pairs']), **score(codegraph['pairs'], truth)},
    }
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({
        'units': result['benchmark']['translation_units'],
        'gold_pairs': result['benchmark']['gold_project_pairs'],
        'timings_ms': result['benchmark']['phase_timings_ms'],
        'yasa': {k: result['yasa'][k] for k in ('tp', 'fp', 'fn', 'precision', 'recall', 'f1')},
        'codegraph': {k: result['codegraph'][k] for k in ('tp', 'fp', 'fn', 'precision', 'recall', 'f1')},
    }, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()