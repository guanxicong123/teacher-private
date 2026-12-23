from django.db import transaction
from django.utils import timezone

from .models import EventTodo


@transaction.atomic
def sync_notification_todos(notification):
    """Keep notification-linked todos aligned with its four-state scheduling."""
    now = timezone.now()
    linked = list(notification.todos.all())
    if notification.state == notification.State.NOTIFIED:
        for todo in linked:
            if not todo.is_done:
                todo.is_done = True
                todo.completed_at = now
                todo.version += 1
                todo.save(
                    update_fields=["is_done", "completed_at", "version", "updated_at"]
                )
        return

    open_linked = [todo for todo in linked if not todo.is_done]
    if notification.scheduled_date is not None:
        if open_linked:
            todo = open_linked[0]
            if todo.due_date != notification.scheduled_date:
                todo.due_date = notification.scheduled_date
                todo.version += 1
                todo.save(update_fields=["due_date", "version", "updated_at"])
        else:
            EventTodo.objects.create(
                event=notification.event,
                student=notification.student,
                notification=notification,
                title=(
                    f"联系{notification.get_relation_display()}"
                    f"（{notification.student.name}）"
                ),
                note="由通知安排自动生成",
                due_date=notification.scheduled_date,
            )
    elif open_linked:
        # Clearing the scheduled date removes the deadline but keeps the todo visible.
        for todo in open_linked:
            if todo.due_date is not None:
                todo.due_date = None
                todo.version += 1
                todo.save(update_fields=["due_date", "version", "updated_at"])


def todo_state_summary(event, just_completed=False):
    todos = list(event.todos.all())
    remaining = sum(1 for todo in todos if not todo.is_done)
    all_done = (
        just_completed
        and len(todos) > 0
        and remaining == 0
        and event.status == event.Status.OPEN
    )
    return {"event_remaining_todos": remaining, "all_todos_done": all_done}
