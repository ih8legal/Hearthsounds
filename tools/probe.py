import cProfile, pstats, io
import entr_probe2
if __name__ == '__main__':
    p = cProfile.Profile(); p.enable(); entr_probe2.main(); p.disable(); s = io.StringIO(); pstats.Stats(p, stream=s).sort_stats("cumulative").print_stats(45); print("PROFILE", s.getvalue()[:7000])
