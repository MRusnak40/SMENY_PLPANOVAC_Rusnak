"""Fictional isolated test data; never seed these fixtures into the application."""
# - Inputs: Artificial values from tests.
# - self: Test instance created by unittest.
# - fixtures: Shared data from fixtures.py.
# - patch: Temporary method or value replacement.
# - Assertions: Actual value, then expected value.


# === Method: settings ===
# Returns shared artificial planning settings for isolated tests.
# Inputs: No arguments from caller.
def settings():
    # - Return the computed result.
    return dict(
        # - dayTotal=1: Required day shift staffing.
        dayTotal=1,
        # - nightTotal=1: Required night shift staffing.
        nightTotal=1,
        # - dayDoctors=0: Required daytime doctor count.
        dayDoctors=0,
        # - nightDoctors=0: Required nighttime doctor count.
        nightDoctors=0,
        # - dayNurses=0: Required daytime nurse count.
        dayNurses=0,
        # - nightNurses=0: Required nighttime nurse count.
        nightNurses=0,
        # - cutoffDays=7: Days before planning starts.
        cutoffDays=7,
        # - coverage='weekdays': Shared staffing day category.
        coverage="weekdays",
        # - limitScope='week': Weekly or period limits.
        limitScope="week",
        # - minDay=0: Minimum day shift count.
        minDay=0,
        # - maxDay=7: Maximum day shift count.
        maxDay=7,
        # - minNight=0: Minimum night shift count.
        minNight=0,
        # - maxNight=7: Maximum night shift count.
        maxNight=7,
        # - minTotal=0: Minimum total shift count.
        minTotal=0,
        # - maxTotal=14: Maximum total shift count.
        maxTotal=14,
        # - maxHours=168: Maximum working hours.
        maxHours=168,
        # - maxConsecutiveDays=7: Maximum consecutive day shifts.
        maxConsecutiveDays=7,
        # - maxConsecutiveNights=7: Maximum consecutive night shifts.
        maxConsecutiveNights=7,
        # - restEnabled=False: Enable minimum rest rule.
        restEnabled=False,
        # - restHours=12: Minimum rest in hours.
        restHours=12,
        # - noDouble=False: Prevent same-day double shifts.
        noDouble=False,
        # - noDayAfterNight=False: Prevent day after night.
        noDayAfterNight=False,
        # - qualification=None: Required qualification name.
        qualification=None,
        # - qualificationDay=0: Qualified doctors required daytime.
        qualificationDay=0,
        # - qualificationNight=0: Qualified doctors required nighttime.
        qualificationNight=0,
    )


# === Method: employee ===
# Returns an artificial employee record using the supplied test ID.
# Input identifier: ID supplied by calling test.
def employee(identifier="2"):
    # - Return the computed result.
    return dict(
        # - id: Record identifier.
        id=identifier,
        # - name='Test Staff': Display name.
        name="Test Staff",
        # - email: Account email address.
        email=f"staff{identifier}@example.com",
        # - role='staff': Account permission role.
        role="staff",
        # - profession='Doctor': Displayed profession name.
        profession="Doctor",
        # - professionType='doctor': Doctor or nurse category.
        professionType="doctor",
        # - active=True: Account activation flag.
        active=True,
        # - qualifications: Employee qualification names.
        qualifications=[],
    )


# === Method: workspace ===
# Returns an artificial workspace for isolated HTTP routing tests.
# Inputs: No arguments from caller.
def workspace():
    # - Return the computed result.
    return dict(
        # - employees: Employee response records.
        employees=[employee()],
        # - schedules: Schedule response records.
        schedules=[],
        # - requests: Employee planning requests.
        requests=[],
        # - swaps: Shift exchange offers.
        swaps=[],
        # - settings: Shared planning configuration.
        settings=settings(),
        # - job=None: Current generation job.
        job=None,
        # - planning: Selected period and cutoff.
        # - month='2027-02': Planning month key.
        # - cutoff='2027-01-25': Last staff request date.
        # - closed=False: Staff request cutoff passed.
        planning=dict(month="2027-02", cutoff="2027-01-25", closed=False),
    )
