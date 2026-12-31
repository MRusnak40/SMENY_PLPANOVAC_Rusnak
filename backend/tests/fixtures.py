"""Fictional isolated test data; never seed these fixtures into the application."""


def settings():
    return dict(
        dayTotal=1,
        nightTotal=1,
        dayDoctors=0,
        nightDoctors=0,
        dayNurses=0,
        nightNurses=0,
        cutoffDays=7,
        coverage="weekdays",
        limitScope="week",
        minDay=0,
        maxDay=7,
        minNight=0,
        maxNight=7,
        minTotal=0,
        maxTotal=14,
        maxHours=168,
        maxConsecutiveDays=7,
        maxConsecutiveNights=7,
        restEnabled=False,
        restHours=12,
        noDouble=False,
        noDayAfterNight=False,
        qualification=None,
        qualificationDay=0,
        qualificationNight=0,
    )


def employee(identifier="2"):
    return dict(
        id=identifier,
        name="Test Staff",
        email=f"staff{identifier}@example.com",
        role="staff",
        profession="Doctor",
        professionType="doctor",
        active=True,
        qualifications=[],
    )


def workspace():
    return dict(
        employees=[employee()],
        schedules=[],
        requests=[],
        swaps=[],
        settings=settings(),
        job=None,
        planning=dict(month="2027-02", cutoff="2027-01-25", closed=False),
    )
