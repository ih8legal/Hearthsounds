import meaning_probe, machine_probe, traceback
if __name__ == "__main__":
    meaning_probe.main()
    try: machine_probe.main({"EX1_350", "CFM_685", "CFM_807"})
    except Exception: traceback.print_exc()
