"""Connectivity-preserving frequency-aware detailed placement for legalized layouts.

Refines wireblock grid positions after legalization to eliminate residual frequency
collisions without introducing overlaps, moving qubits, expanding the layout bounding
box, or degrading coupler connectivity.
"""

from collections import deque
import logging
import time
import torch


_DIRS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def frequency_detailed_place(pos, placedb, params, max_radius=12):
    """Refine wireblock positions on the integer site grid to minimize frequency collisions.

    Args:
        pos: Flat 1D tensor [x_0..x_{N-1}, y_0..y_{N-1}] in scaled placement coordinates.
        placedb: PlaceDB instance (provides node sizes, site_width, row_height, node_in_group).
        params: Params instance (provides num_qubit, potential_collision_map).
        max_radius: Chebyshev search radius (in grid sites) for moves and swaps.

    Returns:
        Refined position tensor on the same device and dtype as `pos`.
    """
    if not getattr(params, "frequency_assign", 0):
        return pos
    collision_map = getattr(params, "potential_collision_map", None)
    if not collision_map:
        return pos

    t0 = time.time()
    device = pos.device
    dtype = pos.dtype
    num_nodes = pos.numel() // 2
    num_movable = placedb.num_movable_nodes
    num_qubit = int(getattr(params, "num_qubit", 0))
    if num_movable <= num_qubit:
        return pos

    site_w = float(placedb.site_width)
    row_h = float(placedb.row_height)
    xl = float(placedb.xl)
    yl = float(placedb.yl)

    pos_cpu = pos.detach().cpu()
    xs = pos_cpu[:num_nodes].numpy()
    ys = pos_cpu[num_nodes:].numpy()
    nsx = placedb.node_size_x
    nsy = placedb.node_size_y

    # Build occupancy grid in integer site coordinates
    occ = {}
    grid_pos = {}
    min_gx, max_gx = 10**9, -10**9
    min_gy, max_gy = 10**9, -10**9

    # Fixed/qubit cells occupy multi-site blocks and remain untouched
    for nid in range(num_qubit):
        gx0 = int(round((float(xs[nid]) - xl) / site_w))
        gy0 = int(round((float(ys[nid]) - yl) / row_h))
        cw = max(1, int(round(float(nsx[nid]) / site_w)))
        ch = max(1, int(round(float(nsy[nid]) / row_h)))
        for dx in range(cw):
            for dy in range(ch):
                occ[(gx0 + dx, gy0 + dy)] = -(nid + 1)  # negative marks fixed/qubit
        min_gx = min(min_gx, gx0)
        max_gx = max(max_gx, gx0 + cw - 1)
        min_gy = min(min_gy, gy0)
        max_gy = max(max_gy, gy0 + ch - 1)

    # Wireblocks (1x1 site cells)
    movable_wireblks = []
    for nid in range(num_qubit, num_movable):
        cw = max(1, int(round(float(nsx[nid]) / site_w)))
        ch = max(1, int(round(float(nsy[nid]) / row_h)))
        gx = int(round((float(xs[nid]) - xl) / site_w))
        gy = int(round((float(ys[nid]) - yl) / row_h))
        if cw != 1 or ch != 1:
            for dx in range(cw):
                for dy in range(ch):
                    occ[(gx + dx, gy + dy)] = -(nid + 1)
            continue
        if (gx, gy) in occ:
            # Skip refinement if input layout is not cleanly grid-legalized
            logging.warning("Frequency DP skipped: grid cell (%d, %d) already occupied", gx, gy)
            return pos
        occ[(gx, gy)] = nid
        grid_pos[nid] = (gx, gy)
        movable_wireblks.append(nid)
        min_gx = min(min_gx, gx)
        max_gx = max(max_gx, gx)
        min_gy = min(min_gy, gy)
        max_gy = max(max_gy, gy)

    if not movable_wireblks:
        return pos

    # Build coupler group membership and collision sets
    node_to_group = {}
    groups = []
    for gid, grp in enumerate(getattr(placedb, "node_in_group", []) or []):
        valid = [int(n) for n in grp if int(n) in grid_pos]
        if valid:
            groups.append(valid)
            for n in valid:
                node_to_group[n] = len(groups) - 1

    collider_sets = {}
    for k, v in collision_map.items():
        nk = int(k)
        if nk in grid_pos and v:
            collider_sets[nk] = {int(c) for c in v if int(c) in grid_pos}

    def cell_collisions(nid, gx, gy, ignore=-1):
        cset = collider_sets.get(nid)
        if not cset:
            return 0
        cnt = 0
        for dx, dy in _DIRS:
            nb = occ.get((gx + dx, gy + dy))
            if nb is not None and nb >= 0 and nb != nid and nb != ignore and nb in cset:
                cnt += 1
        return cnt

    def group_components(gid, override=None):
        if gid is None:
            return 1
        pts = set()
        for n in groups[gid]:
            pts.add(override[n] if (override and n in override) else grid_pos[n])
        visited = set()
        comps = 0
        for pt in pts:
            if pt in visited:
                continue
            comps += 1
            q = deque([pt])
            visited.add(pt)
            while q:
                x, y = q.popleft()
                for dx, dy in _DIRS:
                    nb = (x + dx, y + dy)
                    if nb in pts and nb not in visited:
                        visited.add(nb)
                        q.append(nb)
        return comps

    orig_pos = dict(grid_pos)
    init_collisions = sum(cell_collisions(n, *grid_pos[n]) for n in movable_wireblks) // 2
    has_fragmented = any(group_components(gid) > 1 for gid in range(len(groups)))
    if init_collisions == 0 and not has_fragmented:
        return pos

    moves, swaps = 0, 0
    # Phase 1: strictly preserve coupler connectivity; Phase 2: fallback for stubborn collisions
    for strict_conn in ((True, False) if init_collisions > 0 else ()):
        for _ in range(25):
            improved = False
            colliding = [n for n in movable_wireblks if cell_collisions(n, *grid_pos[n]) > 0]
            if not colliding:
                break
            colliding.sort(key=lambda n: -cell_collisions(n, *grid_pos[n]))

            for nid in colliding:
                gx, gy = grid_pos[nid]
                cur_c = cell_collisions(nid, gx, gy)
                if cur_c == 0:
                    continue

                gid_n = node_to_group.get(nid)
                cur_comp_n = group_components(gid_n)
                ox, oy = orig_pos[nid]
                cset_n = collider_sets.get(nid, set())

                best_action = None
                best_score = (cur_c, 999, 10**9)

                for radius in range(1, max_radius + 1):
                    for dx in range(-radius, radius + 1):
                        for dy in range(-radius, radius + 1):
                            if max(abs(dx), abs(dy)) != radius:
                                continue
                            tx, ty = gx + dx, gy + dy
                            if not (min_gx <= tx <= max_gx and min_gy <= ty <= max_gy):
                                continue

                            target = occ.get((tx, ty))
                            if target is None:
                                nc = cell_collisions(nid, tx, ty, ignore=nid)
                                if nc >= cur_c:
                                    continue
                                delta_comp = group_components(gid_n, {nid: (tx, ty)}) - cur_comp_n
                                if strict_conn and delta_comp > 0:
                                    continue
                                dist = abs(tx - ox) + abs(ty - oy)
                                score = (nc, delta_comp, dist)
                                if score < best_score:
                                    best_score = score
                                    best_action = ('move', tx, ty)
                            elif target >= 0 and target != nid:
                                cur_pair = cur_c + cell_collisions(target, tx, ty)
                                if abs(tx - gx) + abs(ty - gy) == 1 and target in cset_n:
                                    new_pair = (
                                        cell_collisions(nid, tx, ty, ignore=target) + 1
                                        + cell_collisions(target, gx, gy, ignore=nid) + 1
                                    )
                                else:
                                    new_pair = (
                                        cell_collisions(nid, tx, ty, ignore=target)
                                        + cell_collisions(target, gx, gy, ignore=nid)
                                    )
                                if new_pair >= cur_pair:
                                    continue

                                gid_t = node_to_group.get(target)
                                if gid_t == gid_n:
                                    delta_comp = 0
                                else:
                                    cur_comp_t = group_components(gid_t)
                                    delta_comp = (
                                        (group_components(gid_n, {nid: (tx, ty)}) - cur_comp_n)
                                        + (group_components(gid_t, {target: (gx, gy)}) - cur_comp_t)
                                    )
                                if strict_conn and delta_comp > 0:
                                    continue

                                tox, toy = orig_pos[target]
                                dist = abs(tx - ox) + abs(ty - oy) + abs(gx - tox) + abs(gy - toy)
                                score = (cur_c + (new_pair - cur_pair), delta_comp, dist)
                                if score < best_score:
                                    best_score = score
                                    best_action = ('swap', target, tx, ty)

                    if best_action is not None and best_score[0] == 0 and best_score[1] <= 0:
                        break

                if best_action is not None:
                    if best_action[0] == 'move':
                        _, tx, ty = best_action
                        del occ[(gx, gy)]
                        occ[(tx, ty)] = nid
                        grid_pos[nid] = (tx, ty)
                        moves += 1
                    else:
                        _, target, tx, ty = best_action
                        occ[(gx, gy)] = target
                        occ[(tx, ty)] = nid
                        grid_pos[nid] = (tx, ty)
                        grid_pos[target] = (gx, gy)
                        swaps += 1
                    improved = True

            if not improved:
                break

    # Phase 3: reconnect fragmented coupler pieces via 0-collision empty moves or connectivity-preserving 1-swaps
    reconn = 0
    reconn_swaps = 0
    for _ in range(8):
        moved_any = False
        for gid, grp in enumerate(groups):
            if group_components(gid) <= 1:
                continue
            pts_to_n = {grid_pos[n]: n for n in grp}
            visited = set()
            comps = []
            for pt in pts_to_n:
                if pt in visited:
                    continue
                comp = []
                q = deque([pt])
                visited.add(pt)
                while q:
                    x, y = q.popleft()
                    comp.append((x, y))
                    for dx, dy in _DIRS:
                        nb = (x + dx, y + dy)
                        if nb in pts_to_n and nb not in visited:
                            visited.add(nb)
                            q.append(nb)
                comps.append(comp)
            comps.sort(key=len, reverse=True)
            main_set = set(comps[0])
            for minor in comps[1:]:
                for pt in minor:
                    nid = pts_to_n[pt]
                    ox, oy = orig_pos[nid]
                    best_slot = None
                    for mx, my in main_set:
                        for dx, dy in _DIRS:
                            tx, ty = mx + dx, my + dy
                            if (
                                min_gx <= tx <= max_gx
                                and min_gy <= ty <= max_gy
                                and occ.get((tx, ty)) is None
                                and cell_collisions(nid, tx, ty, ignore=nid) == 0
                            ):
                                d = abs(tx - ox) + abs(ty - oy)
                                if best_slot is None or d < best_slot[0]:
                                    best_slot = (d, tx, ty)
                    if best_slot is not None:
                        _, tx, ty = best_slot
                        del occ[pt]
                        occ[(tx, ty)] = nid
                        grid_pos[nid] = (tx, ty)
                        main_set.add((tx, ty))
                        reconn += 1
                        moved_any = True
                        continue

                    # Fallback: 0-collision 1-swap with a neighbor of main_set that strictly reduces components
                    cur_comp_n = group_components(gid)
                    cset_n = collider_sets.get(nid, set())
                    best_swap = None
                    px, py = pt
                    for mx, my in main_set:
                        for dx, dy in _DIRS:
                            tx, ty = mx + dx, my + dy
                            if not (min_gx <= tx <= max_gx and min_gy <= ty <= max_gy):
                                continue
                            target = occ.get((tx, ty))
                            if target is None or target < 0 or target == nid:
                                continue
                            gid_t = node_to_group.get(target)
                            if gid_t == gid:
                                continue
                            # Require 0 collisions after swap
                            if abs(tx - px) + abs(ty - py) == 1 and target in cset_n:
                                continue
                            if (
                                cell_collisions(nid, tx, ty, ignore=target) > 0
                                or cell_collisions(target, px, py, ignore=nid) > 0
                            ):
                                continue
                            # Do not increase target group's components, and strictly reduce our own
                            cur_comp_t = group_components(gid_t)
                            if group_components(gid_t, {target: (px, py)}) > cur_comp_t:
                                continue
                            if group_components(gid, {nid: (tx, ty)}) >= cur_comp_n:
                                continue
                            tox, toy = orig_pos[target]
                            d = abs(tx - ox) + abs(ty - oy) + abs(px - tox) + abs(py - toy)
                            if best_swap is None or d < best_swap[0]:
                                best_swap = (d, target, tx, ty)

                    if best_swap is not None:
                        _, target, tx, ty = best_swap
                        occ[pt] = target
                        occ[(tx, ty)] = nid
                        grid_pos[nid] = (tx, ty)
                        grid_pos[target] = pt
                        main_set.add((tx, ty))
                        reconn_swaps += 1
                        moved_any = True
        if not moved_any:
            break

    final_collisions = sum(cell_collisions(n, *grid_pos[n]) for n in movable_wireblks) // 2
    elapsed_ms = (time.time() - t0) * 1000.0
    logging.info(
        "Frequency detailed placement: collisions %d -> %d (moves=%d, swaps=%d, reconn=%d, reconn_swaps=%d) in %.1f ms",
        init_collisions,
        final_collisions,
        moves,
        swaps,
        reconn,
        reconn_swaps,
        elapsed_ms,
    )

    out_pos = pos_cpu.clone()
    for nid, (gx, gy) in grid_pos.items():
        out_pos[nid] = xl + gx * site_w
        out_pos[nid + num_nodes] = yl + gy * row_h

    return out_pos.to(device=device, dtype=dtype)
