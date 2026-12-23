from django.urls import path

from . import views

urlpatterns = [
    path("conversations/", views.ConversationListView.as_view()),
    path("conversations/<int:pk>/", views.ConversationDetailView.as_view()),
    path("conversations/<int:pk>/messages/", views.MessagesView.as_view()),
    path("conversations/<int:pk>/regenerate/", views.RegenerateView.as_view()),
    path("history/", views.ClearHistoryView.as_view()),
    path("memory/", views.MemoryView.as_view()),
    path("memory/<int:pk>/", views.MemoryItemView.as_view()),
    path("model/", views.ModelStatusView.as_view()),
    path("progress/", views.ProgressView.as_view()),
    path("topics/", views.TopicsView.as_view()),
    path("upload/", views.UploadView.as_view()),
    path("app/version/", views.AppVersionView.as_view()),
    path("attachments/<int:pk>/", views.AttachmentView.as_view()),
    path("topics/<int:pk>/", views.TopicItemView.as_view()),
    path("messages/<int:pk>/rate/", views.RateView.as_view()),
    path("usage/", views.UsageView.as_view()),
    path("onboarding/", views.OnboardingView.as_view()),
    path("daily/", views.DailyTaskView.as_view()),
    path("owner/stats/", views.OwnerStatsView.as_view()),
    path("training/stats/", views.TrainingStatsView.as_view()),
    path("training/link/", views.TrainingLinkView.as_view()),
    path("training/export/", views.TrainingExportView.as_view()),
]
