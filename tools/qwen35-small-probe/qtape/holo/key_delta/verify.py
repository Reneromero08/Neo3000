"""Offline consistency check of the released intervention, cost and CatCAS rows."""
import json

import numpy as np

from study import LAB, PACKET, custody, require, sha256


def verify(r):
    with np.load(custody.path('taps.npz')) as t:
        key = bytes.fromhex(json.loads(custody.path('opening.json').read_bytes())['probe'])
        data = custody.arrange(t, t['terminal'], key)[0]['neural']
    require(sha256(data).hexdigest() == PACKET == r['local']['packet'], 'packet')
    remote = r['catcas']
    require([p['begin'] for p in remote] == list(range(0, 1024, 16)), 'batch coverage')
    for row in remote:
        i = row['begin']
        require(sha256(data[i*384:(i+16)*384]).hexdigest() == row['packet'], 'batch')
        require(row['count'] == row['matched_archived_states'] == 16, 'state identity')
        require(row['archive_dense_max'] == 0 and row['binary32_changes'] == row['sign_changes'] == 0,
                'archive or precision')
        require(0 <= row['state_max_abs'] <= 1e-10 and
                0 <= row['score_max_abs'] == row['archive_candidate_max'] <= 1e-8, 'delta')
    local = r['local']
    require(not local['primary']['passed'] and local['primary']['archive_score_max_abs'] > 1e-8,
            'retain failed local archive gate')
    require(local['recombined']['passed'], 'recombination')
    for name in ('primary', 'recombined'):
        run, audit = local[name], r['oracle'][name]
        require(run['inputs'] == audit['inputs'], 'same stream')
        require(run['state_max_abs'] == audit['state_max_abs'] <= 1e-10 and
                run['score_max_abs'] <= 1e-8 and run['binary32_changes'] == run['sign_changes'] == 0,
                'local equivalence')
        cost = run['key_rows']
        require(sum(cost['unique_by_layer']) == cost['unlimited'] and
                cost['delta'] == audit['rows_candidate']['k'] == run['rows']*18 and
                cost['dense'] == audit['rows_sliced']['k'] == run['rows']*32 and
                (cost['unlimited'] - cost['delta'])*768**2 == run['macs_saved_vs_cache'], 'key MACs')
        require(sum(audit['scalar_oracle'].values())-sum(audit['candidate'].values())
                == audit['saved_vs_scalar'] > 0, 'oracle')
    a, b = r['cache']['dense'], r['cache']['delta']
    require(a['digest'] == local['primary']['dense_scores'] and
            b['digest'] == local['primary']['delta_scores'], 'score identity')
    for x in (a,b):
        require(x['total'] == sum(x['issued'].values()) and
                (x['requests'],x['queries']) == (1016,512), 'full computation')
    require(a['total'] - b['total'] == 2*1016*7*768**2, 'omitted matrices')
    best = a['prefix_oracle'] + sum(r['oracle']['primary']['scalar_oracle'].values())
    require(best > b['total'], 'cache')
    return dict(primary_dense_archive_pass=False, catcas_batches=len(remote),
                worst_catcas=max(p['score_max_abs'] for p in remote),
                worst_state=max(p['state_max_abs'] for p in remote),
                scalar_oracle=best, candidate=b['total'], saved=best-b['total'])


if __name__ == '__main__':
    src = LAB/'neo-mpnet-key-delta-result.json'
    print(json.dumps(verify(json.loads(src.read_bytes())), indent=2))
