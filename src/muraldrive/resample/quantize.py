"""Turn exact cell means into the integer PWM levels actually written.

Two business rules can reconcile the per-cell nearest integer with whole-wall
fidelity.  Both obey the per-cell nearest-dial constraint; at an exact half
step either neighbour is allowed.

``total``   choose the nearest-integer levels whose sum is the ideal whole-wall
            total rounded to its nearest integer (an exact half total rounds
            up).

``seam``    choose levels so that every pair of cells whose ideal brightness
            is equal across the cabinet seam keeps the same real level, and
            keeps the whole-wall sum within one unit of that nearest-integer
            target.  A half step next to the seam is decided together with the
            cell on the other side, never independently.

Selection is deterministic and depends only on the ideal means, never on how
the source was split into microbatches.  ``seam`` is preferred whenever it is
feasible: the joint between the two cabinets is the one place where a
one-dial step is immediately visible, so holding equal ideals equal is worth
the single unit of total brightness the rule permits.  ``total`` is the
fallback that pins the light meter exactly when the seam cannot be held.
When neither rule can be honoured the request is rejected and no frame or
buffer is touched.
"""
from fractions import Fraction
import math
from ..canvas.service import logical_split, seam_pairs

RULES = ('seam','total')


def halves(value):
    """The allowed integer levels for one ideal mean, low end first."""
    low = value.numerator // value.denominator
    high = low+1
    if value-low < high-value:
        return (low,)
    if high-value < value-low:
        return (high,)
    return (low,high)


def total_target(spec, values):
    return math.floor(sum(values)+Fraction(1,2))


def seam_groups(spec, values):
    """Groups of cells that must share a printed level under the seam rule."""
    parent = list(range(spec.size))

    def root(position):
        while parent[position] != position:
            parent[position] = parent[parent[position]]
            position = parent[position]
        return position

    for left,right in seam_pairs(spec):
        if values[left] == values[right]:
            parent[root(right)] = root(left)
    groups = {}
    for position in range(spec.size):
        groups.setdefault(root(position),[]).append(position)
    return [groups[key] for key in sorted(groups)]


def _group_choices(spec, values, group):
    allowed = [set(halves(values[position])) for position in group]
    shared = set.intersection(*allowed)
    if not shared:
        return ()
    return tuple(sorted(shared))


def resolve_total(spec, values, target):
    """Per-cell nearest levels summing exactly to ``target``."""
    options = [halves(value) for value in values]
    low = [choice[0] for choice in options]
    high = [choice[-1] for choice in options]
    if not sum(low) <= target <= sum(high):
        return None
    levels = list(low)
    need = target-sum(low)
    for position,choice in enumerate(options):
        if not need:
            break
        if len(choice) == 2:
            levels[position] = choice[1]
            need -= 1
    if need:
        return None
    return tuple(levels)


def resolve_seam(spec, values, target):
    """Equal seam levels with the whole-wall total within one unit.

    A group is either a seam pair whose ideals are equal or a lone cell.  A
    half-step group may print its low or high dial; because a group only ever
    has one or two members, the reachable extra flux is ``i + 2j``.  Pick the
    deterministic assignment whose total sits nearest ``target`` (ties go to
    the brighter wall, avoiding a dark seam), never more than one unit away.
    """
    groups = seam_groups(spec,values)
    plans = []
    for group in groups:
        shared = _group_choices(spec,values,group)
        if not shared:
            return None
        plans.append((group,shared))
    lowest = sum(len(group)*shared[0] for group,shared in plans)
    singles = sum(1 for group,shared in plans if len(shared)==2 and len(group)==1)
    pairs = sum(1 for group,shared in plans if len(shared)==2 and len(group)==2)
    desired = target-lowest
    reachable = sorted({i+2*j for i in range(singles+1) for j in range(pairs+1)})
    allowed = [delta for delta in reachable if abs(lowest+delta-target) <= 1]
    if not allowed:
        return None
    delta = min(allowed,key=lambda value:(abs(value-desired),-value))
    remaining_single,remaining_pair = delta,0
    # Split delta into singles and pairs deterministically, using as few pairs
    # as possible while keeping the single count in range.
    for count in range(min(singles,delta),-1,-1):
        rest = delta-count
        if rest % 2 == 0 and rest//2 <= pairs:
            remaining_single,remaining_pair = count,rest//2
            break
    else:
        return None
    levels = [0]*spec.size
    for group,shared in plans:
        bright = len(shared)==2 and remaining_single+remaining_pair > 0
        if bright:
            if len(group)==1 and remaining_single:
                remaining_single -= 1
            elif len(group)==2 and remaining_pair:
                remaining_pair -= 1
            else:
                bright = False
        pick = shared[1] if bright else shared[0]
        for position in group:
            levels[position] = pick
    return tuple(levels)


def quantize(spec, values):
    target = total_target(spec,values)
    for name,resolver in (('seam',resolve_seam),('total',resolve_total)):
        levels = resolver(spec,values,target)
        if levels is not None:
            return name,levels,target
    raise ValueError('no integer levels satisfy a whole-wall fidelity rule')


def plan(spec, values):
    """The full auditable report for one composed frame."""
    rule,levels,target = quantize(spec,values)
    left,right = logical_split(spec)
    seams = []
    for row,(a,b) in enumerate(seam_pairs(spec)):
        seams.append({'row':row,'indices':[a,b],'ideal_equal':values[a]==values[b],
                      'levels':[levels[a],levels[b]],'difference':levels[a]-levels[b]})
    return {'rule':rule,'target_total':target,'ideal_total':str(sum(values)),
            'actual_total':sum(levels),'total_error':sum(levels)-target,
            'within_one':abs(sum(levels)-target) <= 1,
            'levels':list(levels),
            'cells':[{'index':index,'x':index%spec.lamps[0],'y':index//spec.lamps[0],
                      'ideal':str(value),'level':level,'error':str(Fraction(level)-value),
                      'cabinet':'left' if index%spec.lamps[0] < spec.seam else 'right'}
                     for index,(value,level) in enumerate(zip(values,levels))],
            'seams':seams,
            'seam_differences':[levels[a]-levels[b] for a,b in seam_pairs(spec)],
            'cabinet_flux':[sum(levels[i] for i in left),sum(levels[i] for i in right)]}
