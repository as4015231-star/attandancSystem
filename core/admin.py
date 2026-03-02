from django.contrib import admin
from django.shortcuts import render, redirect
from django.urls import path
from django import forms
import pandas as pd
from datetime import datetime
from .models import AttendanceRecord, UserProfile
from django.contrib import messages


# फाइल अपलोड करने के लिए फॉर्म
class CsvImportForm(forms.Form):
    csv_file = forms.FileField(label="CSV फाइल चुनें")


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    # एडमिन लिस्ट में दिखने वाले कॉलम्स
    list_display = ('date', 'vehicle_number', 'employee_name', 'employee_id', 'shift_type', 'designation')
    list_filter = ('date', 'shift_type', 'designation')
    search_fields = ('vehicle_number', 'employee_name', 'employee_id')
    change_list_template = "admin/attendance_changelist.html"

    def get_urls(self):
        urls = super().get_urls()
        my_urls = [
            path('import-csv/', self.import_csv),
        ]
        return my_urls + urls

    def import_csv(self, request):
        if request.method == "POST":
            csv_file = request.FILES.get("csv_file")
            if not csv_file:
                self.message_user(request, "कोई फाइल नहीं चुनी गई!", level=messages.ERROR)
                return redirect("..")

            try:
                df = pd.read_csv(csv_file, encoding='latin-1')
                df.columns = [str(c).strip() for c in df.columns]  # कॉलम के नाम साफ़ करना

                success_count = 0
                for _, row in df.iterrows():
                    # तारीख फॉर्मेट को संभालना (आपके CSV के हिसाब से %d-%m-%Y या %m/%d/%Y बदलें)
                    raw_date = str(row['Date']).strip()
                    try:
                        date_obj = pd.to_datetime(raw_date, dayfirst=True).date()

                        AttendanceRecord.objects.update_or_create(
                            date=date_obj,
                            vehicle_number=str(row['vehicle_number']).strip(),
                            shift_type=str(row['Shift Type']).strip(),
                            designation=str(row['Designation']).strip().upper(),
                            defaults={
                                'employee_name': str(row['EMT/PILOT_Name']).strip(),
                                'employee_id': str(row.get('Employee_ID', '')).strip()  # अगर ID हो तो
                            }
                        )
                        success_count += 1
                    except Exception:
                        continue

                self.message_user(request, f"{success_count} रिकॉर्ड्स सफलतापूर्वक अपडेट हुए!")
            except Exception as e:
                self.message_user(request, f"एरर: {str(e)}", level=messages.ERROR)

            return redirect("..")

        form = CsvImportForm()
        payload = {"form": form}
        return render(request, "admin/csv_form.html", payload)


# --- UserProfile एडमिन अपडेट ---
@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    # यूज़र की पूरी जानकारी एक लाइन में देखने के लिए
    list_display = ('user', 'mobile', 'alternate_mobile', 'trial_expiry', 'is_paid', 'paid_until')

    # एडमिन पैनल से सीधे क्लिक करके बदलने के लिए
    list_editable = ('is_paid', 'trial_expiry')

    # सर्च करने के लिए
    search_fields = ('user__username', 'mobile', 'alternate_mobile')

    # फिल्टर करने के लिए
    list_filter = ('is_paid', 'trial_expiry')