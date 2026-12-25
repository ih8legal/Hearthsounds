"""Scratch: what a diamond model's timelines and animators change."""
import struct, zlib
crc = lambda s: zlib.crc32(s.encode()) & 0xffffffff
MATPROPS = "_Intensity _Color _FXIntensity _FXTint _MainTex_ST _MaskIntensity _DistortionIntensity _ColorMul _ColorAdd _AlphaMul _ColorMul2 _DissolveFactor _MiddlePointPos _EffectColor _EffectBlend _MidColor _LastColor _WhiteColor _MainTexScrollX _MainTexScrollY _FXScrollX _FXScrollY _MaskScrollX _MaskScrollY _DistortionScrollX _DistortionScrollY _GlowIntensity _FXScaleX _FXScaleY _Fade _MaskTexture_ST _SecondTex_ST _FXTex_ST _DistortionTexture_ST _EffectTex_ST _EffectTranslate _TintColor _tint _Alpha _MainTexScaleX _MainTexScaleY _MaskScaleX _MaskScaleY _DistortionScaleX _DistortionScaleY _VertexMaskUVScaleOffset _VertexMaskAlphaMul _ScrollX _ScrollY _Color2 _Fx1_Intensity _Fx2_Intensity _Fx3_Intensity _FxIntensity _Fx1_Color _Fx2_Color _Fx3_Color _Fx3_ColorIntensity _FlowMapTranslate _FlowMapScale _MinAlpha _DissolveSmoothness _SecondTexSpeed_NoiseForce _ScrollingSpeed _FadeoutY _FadeTex_ST _FadeIntensity _Transition _Dissolve _Offset _TimeOffset _AnimTime _Cutoff".split()
MAT = {crc(p) & 0x0fffffff: p for p in MATPROPS}
NAMES = {crc(p): p for p in "m_IsActive m_Enabled m_LocalScale.x AnimationSpeed m_Intensity".split()}
def curves(clip):
    """[(path hash, type, attribute, [(time, [4 numbers])...] or constant)]"""
    c = clip["m_MuscleClip"]["m_Clip"]; c = c.get("data", c); b = clip["m_ClipBindingConstant"]["genericBindings"]; out = []
    slots = []
    for g in b: slots += [(g, i) for i in range({1: 3, 2: 4, 3: 3, 4: 3}.get(g["attribute"], 1) if g["typeID"] == 4 else 1)]
    s = c["m_StreamedClip"]; raw = struct.pack(f"<{len(s['data'])}I", *s["data"]); keys = {}; at = 0
    while at < len(raw):
        t, n = struct.unpack_from("<fi", raw, at); at += 8
        for _ in range(n): i, *k = struct.unpack_from("<i4f", raw, at); at += 20; keys.setdefault(i, []).append((t, k))
    n = s["curveCount"]; d = c["m_DenseClip"]; k0 = c.get("m_ConstantClip", {}).get("data", [])
    for i, (g, part) in enumerate(slots):
        if i < n: v = ("keys", keys.get(i, []))
        elif i < n + d["m_CurveCount"]: j = i - n; v = ("dense", d["m_BeginTime"], d["m_SampleRate"], d["m_SampleArray"][j::d["m_CurveCount"]])
        else: j = i - n - d["m_CurveCount"]; v = ("same", k0[j] if j < len(k0) else None)
        out.append((g["path"], g["typeID"], g["attribute"], g.get("customType"), part, v))
    return out
def what(typ, attr, custom):
    if custom == 22 or (typ in (23, 198, 137) and attr not in NAMES): return "mat." + MAT.get(attr & 0x0fffffff, hex(attr)) + ("." + ("rgba" if attr & 0x40000000 else "xyzw")[attr >> 28 & 3] if attr & 0x80000000 or attr & 0x40000000 or attr >> 28 else "")
    if typ == 4: return {1: "place", 2: "turn", 3: "size", 4: "angles"}.get(attr, str(attr))
    return NAMES.get(attr, hex(attr))
