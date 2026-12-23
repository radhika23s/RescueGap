"""Rebuild an exported tile and ask which road decisions depend on a single flag."""
import argparse
import json
from math import cos, radians, hypot
from pathlib import Path
from .graph import Access


def reconstruct(data, facilities=None, include_exits=True):
    west, south, east, north = data['bounds']

    def pixel(lonlat):
        # Match the training graph's 0.01 source-pixel node tolerance, including exits.
        lon, lat = lonlat[:2]
        return (round(1300 * (lon-west) / (east-west), 2),
                round(1300 * (north-lat) / (north-south), 2))

    edges, frontage, exits = {}, {}, set()
    for feature in data['features']:
        p = feature['properties']
        coords = feature['geometry']['coordinates']
        if p['kind'] == 'roads':
            edges[p['id']] = (pixel(coords[0]), pixel(coords[-1]))
        elif p['kind'] == 'buildings':
            frontage[p['id']] = p['frontage']
        elif include_exits and p['kind'] == 'exits':
            exits.add(pixel(coords))

    if facilities is not None:
        # A verified entrance must be near a node. No automatic snap across the tile.
        xscale = 111320 * cos(radians((south+north)/2)) * (east-west) / 1300
        yscale = 111320 * (north-south) / 1300
        nodes = sorted({v for pair in edges.values() for v in pair})
        for point in facilities['features']:
            p = point['properties']
            if point['geometry']['type'] != 'Point' or p.get('amenity') not in ('hospital', 'shelter'):
                raise ValueError('Supply hospital or shelter entrance points')
            if p.get('verified') is not True:
                raise ValueError('Every destination must be manually verified')
            lon, lat = point['geometry']['coordinates'][:2]
            if not west <= lon <= east or not south <= lat <= north:
                raise ValueError('Destination outside tile')
            x, y = pixel((lon, lat))
            def distance(v):
                return hypot((x-v[0])*xscale, (y-v[1])*yscale)
            nearest = min(nodes, key=distance)
            if distance(nearest) > 40:
                raise ValueError('No road node within 40 metres of the entrance')
            exits.add(nearest)
    if not exits:
        raise ValueError('No destinations selected')
    return Access(edges, frontage, exits)


def review(data, mode='predicted', facilities=None, include_exits=True):
    graph = reconstruct(data, facilities, include_exits)
    blocked = {f['properties']['id'] for f in data['features']
               if f['properties']['kind']=='roads' and f['properties'][mode]}
    current = graph.isolated(blocked)
    rows = []
    for road in graph.edges:
        alternate = graph.isolated(blocked ^ {road})
        changed = current ^ alternate
        rows.append(dict(id=road, status='blocked' if road in blocked else 'open',
                         changed=len(changed), buildings=sorted(changed)))
    return dict(eligible=len(graph.before), isolated=sorted(current),
                sensitivity=sorted(rows, key=lambda r: (-r['changed'], r['id'])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('area', type=Path)
    parser.add_argument('--facilities', type=Path, help='Reviewed WGS84 entrance GeoJSON')
    parser.add_argument('--facilities-only', action='store_true')
    parser.add_argument('--mode', choices=['predicted', 'reference'], default='predicted')
    args = parser.parse_args()
    points = json.loads(args.facilities.read_text()) if args.facilities else None
    print(json.dumps(review(json.loads(args.area.read_text()), args.mode,
                            points, not args.facilities_only), indent=2))


if __name__ == '__main__':
    main()
