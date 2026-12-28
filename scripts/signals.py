"""Traffic lights, one kind per city. The driver looks along +x and the lamps face -x; +y is to the driver's left. src/signals.ts lights the lamps, and mirrors where they are."""
from helsinki import *
def head(o, x, y, z, gap, r, shell, back=None, flat=0, visors=True):
    """Housing with three lamps, centred on the middle one."""
    BK = mat((.012, .012, .013), .6); w = r+.05; L = gap+r+.06
    if flat: o.block(x, x+.2, y-L, y+L, z-w, z+w, shell, shell)
    else: o.block(x, x+.2, y-w, y+w, z-L, z+L, shell, shell)
    if back: p = .11; o.block(x+.05, x+.07, y-w-p, y+w+p, z-L-p, z+L+p, back, back)
    for i in (-1, 0, 1):
        cy, cz = (y+i*gap, z) if flat else (y, z+i*gap)
        o.poly([(x-.004, cy+(r+.015)*math.cos(a), cz+(r+.015)*math.sin(a)) for a in [tau*k/14 for k in range(14)]][::-1], BK)
        if visors:
            A = [math.radians(-25+230*k/9) for k in range(10)]
            for a, b in zip(A, A[1:]): o.poly([(x, cy+(r+.02)*math.cos(a), cz+(r+.02)*math.sin(a)), (x, cy+(r+.02)*math.cos(b), cz+(r+.02)*math.sin(b)), (x-.2, cy+(r+.02)*math.cos(b), cz+(r+.02)*math.sin(b)), (x-.2, cy+(r+.02)*math.cos(a), cz+(r+.02)*math.sin(a))], BK)
def build(city):
    class K(globals()['K']):
        def finish(s, name): name.endswith(city) and super().finish(name)      # only this city's
    PO = mat((.10, .105, .10), .5, METAL); YE = mat((.62, .40, .03), .5); GN = mat((.03, .06, .045), .5); GY = mat((.33, .34, .35), .5, METAL); WH = mat((.62, .62, .60), .5); BK = mat((.02, .02, .022), .5); LG = mat((.42, .43, .42), .5, METAL)
    o = K(); o.tube((0, 0, 0), (0, 0, .5), .15, .12, PO, 10); o.tube((0, 0, .5), (0, 0, 5.7), .095, .07, PO, 10); o.tube((0, 0, 5.55), (0, 4.3, 5.85), .055, .038, PO, 7); o.tube((0, 0, 4.4), (0, 1.5, 5.62), .025, .025, PO, 5)       # New York
    head(o, -.2, 4.1, 5.35, .31, .105, YE); head(o, -.2, .32, 3.45, .31, .105, YE); o.block(-.03, .03, .1, .3, 3.35, 3.5, PO); o.block(-.13, .13, -.42, -.08, 2.2, 2.75, YE); o.block(-.02, .02, .4, 1.7, 5.98, 6.28, mat((.015, .16, .07), .5)); o.tube((0, 4.1, 5.7), (0, 4.1, 5.85), .02, .02, PO, 5); o.finish('signal_nyc')
    o = K(); o.tube((0, 0, 0), (0, 0, 6.0), .11, .08, GY, 10); o.tube((0, 0, 5.3), (0, -2.6, 5.3), .045, .04, GY, 7); head(o, -.2, -3.2, 5.3, .36, .14, WH, None, 1); o.block(-.12, .12, .1, .42, 2.3, 3.0, WH); o.finish('signal_tokyo')      # Japan: side by side, on an arm
    o = K(); o.tube((0, 0, 0), (0, 0, .9), .10, .09, GN, 10); o.tube((0, 0, .9), (0, 0, 3.35), .055, .05, GN, 9); head(o, -.17, 0, 2.85, .25, .095, BK); head(o, -.13, 0, 1.45, .10, .035, BK, None, 0, False); o.finish('signal_paris')      # Paris: slim, with a small repeater at the height of the driver's eyes
    o = K(); o.tube((0, 0, 0), (0, 0, 6.3), .10, .075, LG, 10); o.tube((0, 0, 6.15), (0, 3.6, 6.35), .05, .04, LG, 7); head(o, -.2, 0, 3.3, .33, .12, BK, YE); head(o, -.2, 3.4, 5.6, .33, .12, BK, YE); o.finish('signal_dubai')
    o = K(); o.tube((0, 0, 0), (0, 0, 3.6), .06, .055, GY, 9); head(o, -.18, 0, 3.0, .29, .10, BK, YE); o.block(-.1, .1, -.12, -.06, 1.0, 1.25, YE); o.finish('signal_helsinki')
if __name__ == '__main__': pass
