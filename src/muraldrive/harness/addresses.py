"""Convert between row-major image cells and cabinet address buffers."""
from ..canvas.service import logical_split


def mapping(spec, harness):
    index_left,index_right = logical_split(spec)
    return dict(zip(index_left,harness.left)) | dict(zip(index_right,harness.right))


def encode(spec, values, harness):
    locations = mapping(spec,harness)
    return {address:values[index] for index,address in locations.items()}


def decode(spec, packet, harness):
    indexes = mapping(spec,harness)
    if set(indexes.values()) != set(packet):
        raise ValueError('address buffer must cover the entire live harness')
    return [packet[indexes[index]] for index in range(spec.size)]


def moves(spec, first, second):
    former = mapping(spec,first)
    revised = mapping(spec,second)
    return [{'index':index,'before':former[index],'after':revised[index]}
            for index in sorted(former) if former[index] != revised[index]]


def point_addresses(spec, first, current, indices):
    previous = mapping(spec,first)
    active = mapping(spec,current)
    return [{'index':index,'previous':previous[index],'active':active[index],
             'unchanged':previous[index]==active[index]} for index in indices]
