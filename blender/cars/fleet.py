"""Every car the builder knows, behind one door: load("coupe") or load("crossover") gives an object with the same names.
The coupe answers with its own hand-made modules, all others come from numbers (auto.py, lines.py, parts.py, designs.py).
dense() and parts() need Blender."""


def names():
    from designs import DESIGNS
    return ["coupe"] + [d["file"] for d in DESIGNS.values()]


def load(name):
    if name in ("coupe", "rear_drive_coupe"):
        return Coupe()
    from designs import DESIGNS
    key = next((k for k, d in DESIGNS.items() if name in (k, d["file"])), None)
    if key is None:
        raise SystemExit("no car called %s; there are %s" % (name, ", ".join(names())))
    return Numbers(key, DESIGNS[key])


def Numbers(key, design):
    from auto import Shape

    class Car(Shape):
        file, rims = design["file"], tuple(design.get("rims", ()))

        def dense(self, grid):
            from lines import Lines
            from mesh import Dense
            self.K = Lines(self)
            d = Dense(self.SKIN, grid, self.K.cuts(), self.K.lines())
            d.spread(self.K.seeds())
            return d

        def parts(self, d):
            from parts import Parts
            return Parts(self, self.K, d)
    return Car(key, **design)


class Coupe:
    file, key = "coupe", "rear_drive_coupe"

    def __init__(self):
        import coupe
        self.B, self.L, self.W, self.H, self.R, self.SKIN, self.side = coupe.B, coupe.L, coupe.B.W, coupe.B.H, coupe.R, coupe.SKIN, coupe.side
        self.radii, self.A, self.tw, self.gap = (coupe.R, coupe.R), coupe.B.axles, (0.235, 0.235), 0.030

    def track(self):
        return (0.7060, 0.7625)

    def dense(self, grid):
        import coupe_lines as K
        from mesh import Dense
        d = Dense(self.SKIN, grid, K.cuts(), K.lines())
        d.spread(K.PANELS)
        return d

    def parts(self, d):
        import coupe_parts as C
        import kit
        from mesh import Part

        class P:
            STOCK = ["body", "cabin", "door_L", "door_R", "seat_L", "seat_R", "steering", "exhaust_stock", "lip_stock"]
            assemble, far, far_lights = (lambda s: C.assemble(d)), (lambda s, level: C.far(d, level)), (lambda s, level: C.far_lights(d, level))

            lid = C.lid(d)

            def far_small(self, level):
                out = [(kit.layered(C.mirror() + (C.fin() if level == 1 else Part())), (110, 40, 16)[level - 1], True)]
                if level > 1:
                    flat = C.far_strips(d, level)[1]
                    out.append((flat, len(flat.F), True))
                if level < 3:
                    from mesh import REAR
                    out.append((kit.layered(kit.flat_plate(C.on(REAR, [(0, 0.743)])[0], C.SK.normal(C.on(REAR, [(0.02, 0.743)]))[0], 0.003 * level)), (8, 2)[level - 1], False))
                if level == 1:
                    out.append((kit.layered(C.badges()), 220, False))
                out += self.lid.far_small(level)
                return out + ([(q, 110, False) for q in (C.exhaust("stock").both(), kit.layered(C.splitter(0).both()))] if level == 1 else [])
        return P()
