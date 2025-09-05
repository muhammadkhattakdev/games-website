from django.urls import path
from . import views

app_name = 'admin_dashboard'

urlpatterns = [
    # Dashboard home
    path('', views.admin_home, name='home'),
    
    # Quiz Game Management
    path('quiz/', views.quiz_game_management, name='quiz_game'),
    path('quiz/create/', views.create_quiz, name='create_quiz'),
    path('quiz/add-question/', views.add_question, name='add_question'),
    path('quiz/end/', views.end_quiz, name='end_quiz'),
    path('quiz/<str:room_code>/monitor/', views.quiz_monitor, name='quiz_monitor'),
    path('quiz/<str:room_code>/start/', views.start_quiz, name='start_quiz'),
    path('quiz/<str:room_code>/end/', views.end_quiz_by_room_code, name='end_quiz_by_room_code'),
    path('quiz/<str:room_code>/send-question/', views.send_question, name='send_question'),
    path('quiz/<str:room_code>/end-question/', views.end_question, name='end_question'),

# Add these URL patterns to the existing urlpatterns list in admin_dashboard/urls.py

# Add these URL patterns to the existing urlpatterns list in admin_dashboard/urls.py

# ESTIMATION GAME Management - Add these lines to the urlpatterns list
path('estimation/', views.estimation_management, name='estimation_management'),
path('estimation/create/', views.create_estimation_quiz, name='create_estimation_quiz'),
path('estimation/add-question/', views.add_estimation_question, name='add_estimation_question'),
path('estimation/delete-question/', views.delete_estimation_question, name='delete_estimation_question'),
path('estimation/end/', views.end_estimation_quiz, name='end_estimation_quiz'),
path('estimation/<str:room_code>/monitor/', views.estimation_monitor, name='estimation_monitor'),
path('estimation/<str:room_code>/start/', views.start_estimation_quiz, name='start_estimation_quiz'),
path('estimation/<str:room_code>/end/', views.end_estimation_quiz_by_room_code, name='end_estimation_quiz_by_room_code'),
path('estimation/<str:room_code>/send-question/', views.send_estimation_question, name='send_estimation_question'),
path('estimation/<str:room_code>/end-question/', views.end_estimation_question, name='end_estimation_question'),
path('estimation/game/<int:quiz_id>/', views.estimation_game_details, name='estimation_game_details'),

# ESTIMATION API endpoints
path('api/estimation/<str:room_code>/stats/', views.api_estimation_quiz_stats, name='api_estimation_quiz_stats'),
path('api/estimation/<str:room_code>/participants/', views.api_estimation_participants, name='api_estimation_participants'),
path('api/estimation/<str:room_code>/responses/', views.api_estimation_live_responses, name='api_estimation_live_responses'),
path('api/estimation/stats/', views.api_estimation_stats, name='api_estimation_stats'),
path('api/estimation/questions/', views.api_estimation_questions, name='api_estimation_questions'),

    # User Management
    path('users/', views.users_management, name='users'),

    # Analytics  
    path('analytics/', views.analytics, name='analytics'),

    # Settings
    path('settings/', views.settings, name='settings'),
    
    # API Endpoints for real-time data - Quiz Game
    path('api/quiz/<str:room_code>/stats/', views.api_quiz_stats, name='api_quiz_stats'),
    path('api/quiz/<str:room_code>/participants/', views.api_participants, name='api_participants'),
    path('api/quiz/<str:room_code>/responses/', views.api_live_responses, name='api_live_responses'),
    

 # WHERE VIEWS 

    path('where/', views.where_management, name='where_management'),
    
    # Quiz monitoring
    path('where/monitor/<str:room_code>/', views.where_monitor, name='where_monitor'),
    path('where/details/<int:quiz_id>/', views.where_game_details, name='where_game_details'),
    
    # Quiz management endpoints
    path('where/quiz/create/', views.create_where_quiz, name='create_where_quiz'),
    path('where/quiz/start/<str:room_code>/', views.start_where_quiz, name='start_where_quiz'),
    path('where/quiz/end/', views.end_where_quiz, name='end_where_quiz'),
    path('where/quiz/end/<str:room_code>/', views.end_where_quiz_by_room_code, name='end_where_quiz_by_room_code'),
    
    # Question management endpoints
    path('where/question/add/', views.add_where_question, name='add_where_question'),
    path('where/question/delete/', views.delete_where_question, name='delete_where_question'),
    path('where/question/send/<str:room_code>/', views.send_where_question, name='send_where_question'),
    path('where/question/end/<str:room_code>/', views.end_where_question, name='end_where_question'),
    
    # API endpoints for real-time data
    path('api/where/stats/', views.api_where_stats, name='api_where_stats'),
    path('api/where/questions/', views.api_where_questions, name='api_where_questions'),
    path('api/where/<str:room_code>/stats/', views.api_where_quiz_stats, name='api_where_quiz_stats'),
    path('api/where/<str:room_code>/participants/', views.api_where_participants, name='api_where_participants'),
    path('api/where/<str:room_code>/responses/', views.api_where_live_responses, name='api_where_live_responses'),


    # ASSIGN GAME Management
    path('assign/', views.assign_management, name='assign_management'),
    path('assign/create/', views.create_assign_quiz, name='create_assign_quiz'),
    path('assign/add-question/', views.add_assign_question, name='add_assign_question'),
    path('assign/end/', views.end_assign_quiz, name='end_assign_quiz'),
    path('assign/<str:room_code>/monitor/', views.assign_monitor, name='assign_monitor'),
    path('assign/<str:room_code>/start/', views.start_assign_quiz, name='start_assign_quiz'),
    path('assign/<str:room_code>/end/', views.end_assign_quiz_by_room_code, name='end_assign_quiz_by_room_code'),
    path('assign/<str:room_code>/send-question/', views.send_assign_question, name='send_assign_question'),
    path('assign/<str:room_code>/end-question/', views.end_assign_question, name='end_assign_question'),
    
    # ASSIGN API endpoints  
    path('api/assign/<str:room_code>/stats/', views.api_assign_quiz_stats, name='api_assign_quiz_stats'),
    path('api/assign/<str:room_code>/participants/', views.api_assign_participants, name='api_assign_participants'),
    path('api/assign/<str:room_code>/responses/', views.api_assign_live_responses, name='api_assign_live_responses'),

    # Add these URL patterns to the existing urlpatterns list in admin_dashboard/urls.py

# WHO IS LYING GAME Management
path('who/', views.who_management, name='who_management'),
path('who/create/', views.create_who_quiz, name='create_who_quiz'),
path('who/add-question/', views.add_who_question, name='add_who_question'),
path('who/end/', views.end_who_quiz, name='end_who_quiz'),
path('who/<str:room_code>/monitor/', views.who_monitor, name='who_monitor'),
path('who/<str:room_code>/start/', views.start_who_quiz, name='start_who_quiz'),
path('who/<str:room_code>/end/', views.end_who_quiz_by_room_code, name='end_who_quiz_by_room_code'),
path('who/<str:room_code>/send-question/', views.send_who_question, name='send_who_question'),
path('who/<str:room_code>/end-question/', views.end_who_question, name='end_who_question'),
path('who/game/<int:quiz_id>/', views.who_game_details, name='who_game_details'),

# WHO IS LYING API endpoints  
path('api/who/<str:room_code>/stats/', views.api_who_quiz_stats, name='api_who_quiz_stats'),
path('api/who/<str:room_code>/participants/', views.api_who_participants, name='api_who_participants'),
path('api/who/<str:room_code>/responses/', views.api_who_live_responses, name='api_who_live_responses'),
path('api/who/stats/', views.api_who_stats, name='api_who_stats'),
path('api/who/questions/', views.api_who_questions, name='api_who_questions'),

# Add these URL patterns to the existing urlpatterns list in admin_dashboard/urls.py

# WHO IS THAT GAME Management
path('who-that/', views.who_that_management, name='who_that_management'),
path('who-that/create/', views.create_who_that_quiz, name='create_who_that_quiz'),
path('who-that/add-question/', views.add_who_that_question, name='add_who_that_question'),
path('who-that/delete-question/', views.delete_who_that_question, name='delete_who_that_question'),
path('who-that/end/', views.end_who_that_quiz, name='end_who_that_quiz'),
path('who-that/<str:room_code>/monitor/', views.who_that_monitor, name='who_that_monitor'),
path('who-that/<str:room_code>/start/', views.start_who_that_quiz, name='start_who_that_quiz'),
path('who-that/<str:room_code>/end/', views.end_who_that_quiz_by_room_code, name='end_who_that_quiz_by_room_code'),
path('who-that/<str:room_code>/send-question/', views.send_who_that_question, name='send_who_that_question'),
path('who-that/<str:room_code>/end-question/', views.end_who_that_question, name='end_who_that_question'),
path('who-that/game/<int:quiz_id>/', views.who_that_game_details, name='who_that_game_details'),

# WHO IS THAT API endpoints
path('api/who-that/<str:room_code>/stats/', views.api_who_that_quiz_stats, name='api_who_that_quiz_stats'),
path('api/who-that/<str:room_code>/participants/', views.api_who_that_participants, name='api_who_that_participants'),
path('api/who-that/<str:room_code>/responses/', views.api_who_that_live_responses, name='api_who_that_live_responses'),
path('api/who-that/stats/', views.api_who_that_stats, name='api_who_that_stats'),
path('api/who-that/questions/', views.api_who_that_questions, name='api_who_that_questions'),

# Add these URL patterns to the existing urlpatterns list in admin_dashboard/urls.py

# BLACKJACK QUIZ Management
path('blackjack/', views.blackjack_management, name='blackjack_management'),
path('blackjack/create/', views.create_blackjack_quiz, name='create_blackjack_quiz'),
path('blackjack/add-question/', views.add_blackjack_question, name='add_blackjack_question'),
path('blackjack/delete-question/', views.delete_blackjack_question, name='delete_blackjack_question'),
path('blackjack/end/', views.end_blackjack_quiz, name='end_blackjack_quiz'),
path('blackjack/<str:room_code>/monitor/', views.blackjack_monitor, name='blackjack_monitor'),
path('blackjack/<str:room_code>/start/', views.start_blackjack_quiz, name='start_blackjack_quiz'),
path('blackjack/<str:room_code>/end/', views.end_blackjack_quiz_by_room_code, name='end_blackjack_quiz_by_room_code'),
path('blackjack/<str:room_code>/send-question/', views.send_blackjack_question, name='send_blackjack_question'),
path('blackjack/<str:room_code>/end-question/', views.end_blackjack_question, name='end_blackjack_question'),
path('blackjack/game/<int:quiz_id>/', views.blackjack_game_details, name='blackjack_game_details'),

# BLACKJACK API endpoints
path('api/blackjack/<str:room_code>/stats/', views.api_blackjack_quiz_stats, name='api_blackjack_quiz_stats'),
path('api/blackjack/<str:room_code>/participants/', views.api_blackjack_participants, name='api_blackjack_participants'),
path('api/blackjack/<str:room_code>/responses/', views.api_blackjack_live_responses, name='api_blackjack_live_responses'),
path('api/blackjack/stats/', views.api_blackjack_stats, name='api_blackjack_stats'),
path('api/blackjack/questions/', views.api_blackjack_questions, name='api_blackjack_questions'),

]