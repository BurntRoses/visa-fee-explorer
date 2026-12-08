"""Recover superseded model inputs before the master ledger is built."""
import json


def read_rows(path):
    return json.loads(path.read_bytes())


def old_edges(root, destination):
    model = root / 'data/estimates/global_asia_me_europe_flows.json'
    edges = [r.copy() for r in read_rows(model)['flows'] if r['receiver'] == destination]
    rates = {}
    for package in ('schengen_fx', 'global_asia_me_europe'):
        for r in read_rows(root / 'data/research' / package / 'fx.json'):
            rates[r['year'], r['currency']] = r['usd_per_unit']
    for r in edges:
        y, currency = r['year'], r['currency']
        usd = 1 if currency == 'USD' else rates[y, currency]
        r['amount_cny'] = r['amount'] * usd / rates[y, 'CNY']
    return edges
