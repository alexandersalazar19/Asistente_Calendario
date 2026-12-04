from datetime import datetime,time,timedelta

dayOffsets={
    "examen":[14,7,5,3,2,1],
    "proyecto":[7,5,3,2,1],
    "revision":[7,5,3,2,1],
    "tarea":[3,1],
    "otro":[3,1]
}
reminderHour=8
hoursBefore=1
noClassReminderHour=20

def buildReminders(category,dueAt,now=None):
    """ calcula los avisos que aun tienen sentido para una entrega """
    now=now or datetime.now()
    result=[]

    # avisos por dias, siempre a la hora fija
    for days in dayOffsets.get(category,dayOffsets["otro"]):
        remindAt=(dueAt-timedelta(days=days)).replace(hour=reminderHour,minute=0,second=0,microsecond=0)
        if remindAt>now:result.append((remindAt,f"days:{days}"))

    # aviso de ultima hora
    lastCall=dueAt-timedelta(hours=hoursBefore)
    if lastCall>now:result.append((lastCall,"hour"))
    return sorted(result)

def buildNoClassReminder(day,now=None):
    """ calcula el aviso de sin clases (la noche anterior), o None si ya paso """
    now=now or datetime.now()
    remindAt=datetime.combine(day-timedelta(days=1),time(noClassReminderHour,0))
    return remindAt if remindAt>now else None