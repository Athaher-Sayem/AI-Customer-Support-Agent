def propose_by_names(schema):
    from .mapping import _heuristic_proposals

    return _heuristic_proposals(schema)
