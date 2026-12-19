"""FatBee XZ section shared by the plate, board development and fit checks (mm)."""
import math

HALF_WIDTH = 152.8
RISE = 12.7
FLAT = 10.0                     # level half-spine
BLEND = 20.0                    # arc length at the plate top, not the PCB
SPOTFACE = 0.20
SPACE_RECESS = 0.45


def solve_angle():
    lo, hi = 0.0, math.radians(30)
    for _ in range(60):
        a = (lo + hi) / 2
        r = BLEND / a
        wing = HALF_WIDTH - FLAT - r * math.sin(a)
        if r * (1 - math.cos(a)) + wing * math.tan(a) < RISE:
            lo = a
        else:
            hi = a
    return (lo + hi) / 2


ANGLE = solve_angle()
RADIUS = BLEND / ANGLE


def arc(a, depth=0.0):
    return FLAT + (RADIUS - depth)*math.sin(a), RISE - RADIUS + (RADIUS - depth)*math.cos(a)


def surface(u, depth=0.0):
    """Developed length u on a concentric surface -> X, Z, signed normal angle."""
    if abs(u) <= FLAT:
        return u, RISE - depth, 0.0
    turn = min(ANGLE, (abs(u) - FLAT) / (RADIUS - depth))
    x, z = arc(turn, depth)
    run = max(0.0, abs(u) - FLAT - (RADIUS - depth)*ANGLE)
    return (math.copysign(x + run*math.cos(turn), u), z - run*math.sin(turn),
            math.copysign(turn, u))


def seat(u, space):
    """Return the plate tangent datum, actual seat tilt and local spotface depth."""
    x, z, tilt = surface(u)
    recess = SPOTFACE if FLAT - 9 < abs(u) < FLAT + BLEND + 9 else 0.0
    if space:
        recess = SPACE_RECESS
        # Keep both stabilizers on one plane, just below the crest.
        limit = math.asin((RISE - z + recess - 0.02) / 17.8)
        tilt = math.copysign(min(abs(tilt), limit), tilt)
    return x, z, tilt, recess


def developed_x(u, space, depth):
    """Project along the actual switch axis, then unroll at the PCB neutral layer.

    Local seat offsets are height targets for the slotted fingers, not changes to
    the global cylinder radius. The projection fixes X; it does not predict strain.
    """
    x, _, tilt, recess = seat(u, space)
    target = x - (depth + recess)*math.sin(tilt)
    return unroll_x(target, depth)


def unroll_x(target, depth):
    """Convert world X at a given depth below the smooth plate to flat pattern X."""
    edge, _ = arc(ANGLE, depth)
    r = RADIUS - depth
    if abs(target) <= FLAT:
        return target
    if abs(target) < edge:
        return math.copysign(FLAT + r*math.asin((abs(target) - FLAT)/r), target)
    return math.copysign(FLAT + r*ANGLE + (abs(target) - edge)/math.cos(ANGLE), target)
