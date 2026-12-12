
import logging
import threading

from backend.services.background_scheduler import (
    BackgroundFarmScheduler,
    get_execution_mode
)
from backend.services.crop_config import get_crop_config


logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | "
        "%(levelname)s | "
        "%(message)s"
    )
)


def main():
    try:
        mode = get_execution_mode(get_crop_config())
    except Exception:
        mode = "MONITOR_ONLY"

    print("=" * 65)
    print("UZHAVANAI - BACKGROUND FARM SCHEDULER")
    print("=" * 65)

    print(f"Mode              : {mode}")
    print("Schedule storage  : Cloud Firestore")
    print("Motor monitoring  : Firebase RTDB")
    print("Timezone          : Asia/Kolkata")
    print("Physical operation: DISABLED")
    print("Motor commands    : " + ("SIMULATION ONLY" if mode == "AUTOMATIC_SIMULATION" else "DISABLED"))
    print("=" * 65)

    stop_event = threading.Event()

    scheduler = BackgroundFarmScheduler()

    try:

        scheduler.run(stop_event)

    except KeyboardInterrupt:

        print("\nStopping scheduler...")

    finally:

        stop_event.set()

        print("Scheduler stopped safely.")


if __name__ == "__main__":

    main()
