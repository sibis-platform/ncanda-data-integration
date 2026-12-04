#!/usr/bin/env python
"""
Pre-deploy check for selfreport2csv's IMPORT_RENAMES and DAG handling.

1. For every rename whose Self-Report and Import names differ, print field
   type and choices in Self-Report, Imported from Laptops and Data Entry,
   flagging pairs whose codings differ from Data Entry (e.g. a *_v2
   dropdown landing in a text field that used to hold "CA"). Import fields
   are almost all text, so the comparison that matters is against Data
   Entry, or against what LimeSurvey stored when there is no Data Entry field.
   yesno -> Y/N is fine: update_visit_data maps 1/0 and Y/N alike.
2. Compare the DAG unique names used in Self-Report records with those in
   the Import project (selfreport2csv now passes the DAG explicitly).

Read-only. Run in the pipeline container from this directory:
    python check_selfreport_renames.py
"""
import importlib.machinery
import importlib.util
import os
import sys

import sibispy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
loader = importlib.machinery.SourceFileLoader(
    "selfreport2csv", os.path.join(HERE, "selfreport2csv"))
spec = importlib.util.spec_from_loader("selfreport2csv", loader)
sr2csv = importlib.util.module_from_spec(spec)
loader.exec_module(sr2csv)


def describe(meta, name):
    base = name.split("___")[0]
    f = meta.get(name) or meta.get(base)
    if not f:
        return None
    choices = f.get("select_choices_or_calculations", "") or ""
    validation = f.get("text_validation_type_or_show_slider_number", "") or ""
    return f"{f['field_type']}{'/' + validation if validation else ''}" + (
        f"  [{choices[:90]}]" if choices and f["field_type"] != "calc" else "")


def main():
    session = sibispy.Session(opt_api={"self_report": None})
    if not session.configure():
        sys.exit("sibispy session not configured")
    sr = session.connect_server("self_report")
    imp = session.connect_server("import_laptops")
    de = session.connect_server("data_entry")
    sr_meta = {f["field_name"]: f for f in sr.metadata}
    imp_meta = {f["field_name"]: f for f in imp.metadata}
    de_meta = {f["field_name"]: f for f in de.metadata}

    print("== Renamed fields: Self-Report -> Import (-> Data Entry)\n")
    for src, dst in sr2csv.IMPORT_RENAMES.items():
        if src.endswith("_timestamp"):
            continue
        # checkbox exports were renamed after ___ -> _ ; recover the source
        src_name = src if src in sr_meta else src.rsplit("_", 1)[0]
        s, i, d = describe(sr_meta, src_name), describe(imp_meta, dst), describe(de_meta, dst)
        if s is None and i is None:
            continue
        flag = ""
        s_type = s.split("  ")[0] if s else ""
        s_coded = bool(s) and "[" in s
        if d:
            d_type = d.split("  ")[0]
            if s_coded and "[" in d and s.split("[")[1] != d.split("[")[1]:
                flag = "  <-- choices differ from Data Entry"
            elif s_coded and "[" not in d:
                flag = "  <-- coded in Self-Report, text in Data Entry: codes will land as text"
            elif s_type.split("/")[0] != d_type.split("/")[0] and s_type != "yesno":
                flag = "  <-- type differs from Data Entry"
        elif s_coded:
            flag = "  <-- coded in Self-Report; check what LimeSurvey stored in Import"
        if src == getattr(sr2csv, "STATE_FIELD", (None,))[0]:
            flag = "  (codes recoded to state abbreviations by recode_values)"
        print(f"{src} -> {dst}{flag}")
        print(f"    self-report: {s}")
        print(f"    import:      {i}")
        if d:
            print(f"    data entry:  {d}")

    print("\n== DAG unique names in use")
    for label, proj in (("self-report", sr), ("import", imp)):
        df = proj.export_records(fields=[proj.def_field],
                                 export_data_access_groups=True,
                                 format_type="df")
        dags = sorted(df["redcap_data_access_group"].dropna().unique()) \
            if "redcap_data_access_group" in df.columns else []
        print(f"  {label:12s} {dags}")


if __name__ == "__main__":
    main()
