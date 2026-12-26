import cProfile, pstats, io
import entr_probe2
if __name__ == '__main__':
    p = cProfile.Profile(); p.enable(); entr_probe2.main({"Ragnaros": "CORE_EX1_298", "Reska": "WW_373"}, frames=2); p.disable(); s = io.StringIO(); pstats.Stats(p, stream=s).sort_stats("tottime").print_stats(40); print("PROFILE", s.getvalue()[:7000]); s = io.StringIO(); pstats.Stats(p, stream=s).sort_stats("cumulative").print_stats("tools/", 60); print("PROFILE2", s.getvalue()[:9000])
