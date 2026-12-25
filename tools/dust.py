"""Scratch: the dust of a landing minion, moved the way Unity moves it."""
import math
import cv2, numpy as np
def hermite(keys, x):
    if x <= keys[0][0]: return keys[0][1]
    for (t0, v0, _, o), (t1, v1, i, _) in zip(keys, keys[1:]):
        if x < t1: d = t1 - t0; u = (x - t0) / d; return (2 * u**3 - 3 * u**2 + 1) * v0 + (u**3 - 2 * u**2 + u) * o * d + (3 * u**2 - 2 * u**3) * v1 + (u**3 - u**2) * i * d
    return keys[-1][1]
KINDS = {
    "normal": dict(n=50, life=(1, 1.5), speed=7, alpha=(.478, 1), size=(.4, .8), grow=[(0, .223, 0, 0), (1, 1, 0, 0)], fast=[(0, 1, -2, -2), (.081, .117, 0, 0)], slow=[(0, 1, 0, 0), (.021, .11, -.033, -.033), (1, 0, 0, 0)], tint=(.799, .729, .65, .549), tiles=2, rate=1, fade=0, damp=1),
    "medium": dict(n=45, life=(.5, 2), speed=7, alpha=(.282, 1), size=(.4, .8), grow=[(0, .456, 0, 0), (1, 1, 0, 0)], fast=[(0, 1, -2, -2), (.081, .117, 0, 0)], slow=[(0, 1, 0, 0), (.021, .11, -.033, -.033), (1, 0, 0, 0)], tint=(.799, .729, .65, .549), tiles=2, rate=1.5, fade=.282, damp=1),
    "large": dict(n=60, life=(2, 2.8), speed=6, alpha=(1, 1), size=(.4, 1.1), grow=[(0, .252, -.104, -.104), (1, 1, 0, 0)], fast=[(0, 1, -899, -899), (.004, .019, 0, 0)], slow=None, tint=(.545, .549, .54, .549), tiles=1, rate=1, fade=0, damp=.06),
}
class Dust:
    def __init__(self, kind, tex, spread=(.374, .374), seed=1):
        """tex: float rgba, spread: where it starts, in game units to the right and up"""
        k = self.k = KINDS[kind]; r = np.random.default_rng(seed); n = k["n"]; self.tex = tex; a = r.uniform(0, 2 * math.pi, n)
        self.dir = np.stack([np.cos(a), np.sin(a)], 1); self.at = self.dir * np.array(spread); self.life = r.uniform(*k["life"], n); self.alpha = r.uniform(*k["alpha"], n); self.size = r.uniform(*k["size"], n) * 6.322; self.tile = r.integers(0, k["tiles"] ** 2, n); self.mix = r.uniform(0, 1, n); self.turn = np.zeros(n); self.speed = np.full(n, float(k["speed"])); self.age = np.zeros(n)
    def step(self, dt, far=1.0):
        k = self.k; dt *= k["rate"]; self.age += dt; u = self.age / self.life
        for i in range(len(u)):
            if u[i] >= 1: continue
            top = 7.14 * hermite(k["fast"], u[i]); low = 7.14 * hermite(k["slow"], u[i]) if k["slow"] else top; limit = low + (top - low) * self.mix[i]
            if self.speed[i] > limit: self.speed[i] = limit + (self.speed[i] - limit) * (1 - k["damp"]) ** (dt * 30)
            self.at[i] += self.dir[i] * self.speed[i] * dt * far; self.turn[i] += .785 * dt
    def draw(self, page, center, unit, bright=1.0, strength=1.0, tint=None, scale=1.0):
        """page: float rgb 0..1"""
        k = self.k; h, w = page.shape[:2]; t = self.tex.shape[0] // k["tiles"]; c = tint or k["tint"]
        for i in np.argsort(-self.age / self.life, kind="stable"):
            u = self.age[i] / self.life[i]
            if u >= 1: continue
            fade = 1 if u < k["fade"] else 1 - (u - k["fade"]) / (1 - k["fade"]); y, x = divmod(int(self.tile[i]), k["tiles"]); sprite = self.tex[y * t:(y + 1) * t, x * t:(x + 1) * t]
            s = self.size[i] * scale * hermite(k["grow"], u) * unit / t; co, si = math.cos(self.turn[i]) * s, math.sin(self.turn[i]) * s; px, py = center[0] + self.at[i][0] * unit, center[1] - self.at[i][1] * unit
            m = np.array([[co, -si, px - (co - si) * t / 2], [si, co, py - (si + co) * t / 2]]); im = cv2.warpAffine(sprite, m, (w, h), flags=cv2.INTER_LINEAR if s > .5 else cv2.INTER_AREA, borderValue=(0, 0, 0, 0))
            a = np.clip(im[..., 3:] * c[3] * 2 * self.alpha[i] * fade, 0, 1) * strength; page[:] = page * (1 - a) + np.clip(im[..., :3] * np.array(c[:3]) * bright, 0, 1) * a
