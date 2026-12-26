import cast_probe, cast_try
if __name__ == '__main__':
    import io, contextlib
    from game_files import Game
    from game_parts import Parts
    from game_sounds import Reader
    with contextlib.redirect_stdout(io.StringIO()): cast_probe.main()
    g = Game(); r = Reader(g); cast_try.main(Parts(g, r))
