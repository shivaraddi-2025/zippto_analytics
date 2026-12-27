"""Run the full pipeline in order: M1 -> M2 -> M3 -> M4 -> bonus -> reconcile."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import answer_questions
import bonus
import clean_data
import experiment
import reconcile
import unit_economics

if __name__ == "__main__":
    print("== M1 clean_data ==");        clean_data.run()
    print("== M2 unit_economics ==");    unit_economics.run()
    print("== M3 answer_questions ==");  answer_questions.run()
    print("== M4 experiment ==");        experiment.run()
    print("== bonus ==");                bonus.night_users_daytime_behaviour(); bonus.forecast_night_demand()
    print("== reconcile ==");            reconcile.run()
    print("\nDone. Now run: streamlit run app.py")
