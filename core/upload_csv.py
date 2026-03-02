import pandas as pd
from datetime import datetime
from .models import AttendanceRecord


def import_attendance_from_csv(file_path):
    # CSV फाइल को पढ़ना
    df = pd.read_csv(file_path)

    records_created = 0

    for index, row in df.iterrows():
        try:
            # तारीख को सही फॉर्मेट (YYYY-MM-DD) में बदलना
            raw_date = str(row['Date'])
            date_obj = datetime.strptime(raw_date, '%m/%d/%Y').date()

            # डेटाबेस में सेव करना (अगर पहले से है तो दोबारा नहीं बनेगा)
            AttendanceRecord.objects.get_or_create(
                date=date_obj,
                vehicle_number=row['vehicle_number'],
                shift_type=row['Shift Type'],
                defaults={
                    'employee_name': row['EMT/PILOT_Name'],
                    'designation': row['Designation']
                }
            )
            records_created += 1
        except Exception as e:
            print(f"Error at row {index}: {e}")

    print(f"Successfully processed {records_created} records!")