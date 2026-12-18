#!/usr/bin/env python3
"""Read-only probe of the actual pinned public Model Mechanisms B1 JSON Schema.

This produces NO experiment admitted as a world-systems treatment. The probe
intentionally demonstrates the semantic gap before anyone projects into B1.
"""
from __future__ import annotations
import copy
import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator


def test_contract(schema_path: str) -> dict:
    schema=json.loads(Path(schema_path).read_text(encoding='utf-8'))
    Draft202012Validator.check_schema(schema)
    validate=Draft202012Validator(schema)
    sample={
        'schema_version':1,
        'campaign_id':'worlds-r5', 'design_id':'schema-probe',
        'cell_id':'baseline', 'rep_id':0, 'phase':'preflight',
        'hypothesis_id':'allocation-order',
        'primary_outcome':'served_total',
        'method':{'family':'other','implementation':'original-stdlib-probe','source_revision':'r5-public-2026-12-09'},
        'treatment':{'kind':'none','factors':{'sample_stock':2}},
        'control':{'comparator_cell_id':None,'compute_match_basis':None},
        'workload':{'suite':'original-synthetic-worlds','split':'explore','dataset_ref':'generated-artificial-v1'},
        'execution':{'seed':0,'environment_ref':'public-ubuntu-cpu','resource_class':'cpu'},
        'provenance':{'repository':'SemperSupra/oxce-mods','source_revision':'r5-public-2026-12-09'},
    }
    controls={}
    controls['baseline_valid']=not list(validate.iter_errors(sample))
    altered=copy.deepcopy(sample)
    altered['treatment']['kind']='world-resource-allocation'
    controls['typed_world_intervention_rejected']=bool(list(validate.iter_errors(altered)))
    altered=copy.deepcopy(sample)
    altered['method']['family']='world-simulation'
    controls['typed_world_family_rejected']=bool(list(validate.iter_errors(altered)))
    altered=copy.deepcopy(sample)
    # This representation passes structural schema but falsely claims *no*
    # treatment while asking for an active intervention in free-form factors.
    altered['treatment']['factors']['active_world_intervention']='resource-reallocation'
    controls['semantically_false_none_is_schema_valid']=not list(validate.iter_errors(altered))
    altered=copy.deepcopy(sample)
    altered['observer_information_access']='omniscient'
    controls['unknown_top_level_rejected']=bool(list(validate.iter_errors(altered)))
    altered=copy.deepcopy(sample)
    del altered['execution']['seed']
    controls['missing_seed_rejected']=bool(list(validate.iter_errors(altered)))
    observed=all(controls.values())
    return {
        'schema':'oxce.world-systems.b1-adapter-probe.v1',
        'structural_probe':'PASS' if observed else 'FAIL',
        'checked_controls':controls,
        'typed_world_intervention_supported':False,
        'honest_world_treatment_adapter_admitted':False,
        'missing_design_semantics':['world-specific treatment kind','factor-to-executable-law bindings','experimental unit / nesting','actor-visible knowledge boundary','scheduler/timebase semantics','cross-engine state/event schema'],
        'recommendation':'retain an external world-specific experiment manifest; request narrow typed extension under B1 owner, no forced kind=none mapping',
        'scientific_result':False,
    }

if __name__=='__main__':
    if len(sys.argv)!=2:
        print('usage: probe_b1.py /path/to/actual-pinned/doe-cell.schema.json',file=sys.stderr)
        sys.exit(2)
    out=test_contract(sys.argv[1])
    print(json.dumps(out,sort_keys=True))
    if out['structural_probe']!='PASS':sys.exit(1)
