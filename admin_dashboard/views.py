from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.db.models import Count, Q, Avg
from django.utils import timezone
import json
from QuizGame.models import Quiz, QuizQuestion, QuizParticipant, QuizAnswer, QuizSession




def is_admin(user):
    """Check if user is admin/staff"""
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def admin_required(view_func):
    """Decorator to require admin access"""
    return user_passes_test(is_admin, login_url='/')(view_func)


@admin_required
def admin_home(request):
    """Admin dashboard home page"""
    context = {
        'total_users': User.objects.count(),
        'total_quizzes': Quiz.objects.count(),
        'active_quizzes': Quiz.objects.filter(status='active').count(),
        'total_questions': QuizQuestion.objects.count(),
    }
    return render(request, 'admin_dashboard/index.html', context)


@admin_required
def quiz_game_management(request):
    """Quiz game management page"""
    quizzes = Quiz.objects.all().order_by('-created_at')[:20]  # Latest 20 quizzes
    total_questions = QuizQuestion.objects.count()
    
    context = {
        'quizzes': quizzes,
        'total_questions': total_questions,
    }
    return render(request, 'admin_dashboard/quiz_management.html', context)


@admin_required
def quiz_monitor(request, room_code):
    """Real-time quiz monitoring page"""
    quiz = get_object_or_404(Quiz, room_code=room_code)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:quiz_game')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    available_questions = QuizQuestion.objects.filter(created_by=request.user).order_by('-created_at')
    
    # Get or create quiz session
    quiz_session, created = QuizSession.objects.get_or_create(quiz=quiz)
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'available_questions': available_questions,
        'quiz_session': quiz_session,
    }
    return render(request, 'admin_dashboard/quiz_monitor.html', context)


@admin_required
@require_POST
def create_quiz(request):
    """Create a new quiz via AJAX"""
    try:
        quiz = Quiz.objects.create(
            title="Quick Quiz",
            creator=request.user,
            status='waiting'
        )
        
        # Create associated quiz session
        QuizSession.objects.create(quiz=quiz)
        
        return JsonResponse({
            'success': True,
            'room_code': quiz.room_code,
            'quiz_id': quiz.id
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def add_question(request):
    """Add a new question via AJAX"""
    try:
        question_text = request.POST.get('question_text', '').strip()
        question_type = request.POST.get('question_type', 'multiple_choice')
        points = int(request.POST.get('points', 10))
        time_limit = int(request.POST.get('time_limit', 30))
        correct_answer = request.POST.get('correct_answer', '').strip()
        explanation = request.POST.get('explanation', '').strip()
        
        # Validate required fields
        if not question_text or not correct_answer:
            return JsonResponse({
                'success': False,
                'error': 'Question text and correct answer are required.'
            }, status=400)
        
        # Create question
        question = QuizQuestion.objects.create(
            question_text=question_text,
            question_type=question_type,
            points=points,
            time_limit=time_limit,
            correct_answer=correct_answer,
            explanation=explanation,
            created_by=request.user
        )
        
        # Add options for multiple choice
        if question_type == 'multiple_choice':
            question.option_a = request.POST.get('option_a', '').strip()
            question.option_b = request.POST.get('option_b', '').strip()
            question.option_c = request.POST.get('option_c', '').strip()
            question.option_d = request.POST.get('option_d', '').strip()
            question.save()
        
        return JsonResponse({
            'success': True,
            'question_id': question.id
        })
    except ValueError as e:
        return JsonResponse({
            'success': False,
            'error': 'Invalid numeric values provided.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_quiz(request):
    """End a quiz via AJAX"""
    try:
        data = json.loads(request.body)
        quiz_id = data.get('quiz_id')
        
        quiz = get_object_or_404(Quiz, id=quiz_id)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def start_quiz(request, room_code):
    """Start a quiz"""
    try:
        quiz = get_object_or_404(Quiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to start this quiz.'
            }, status=403)
        
        quiz.start_quiz()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_quiz_by_room_code(request, room_code):
    """End a quiz by room code"""
    try:
        quiz = get_object_or_404(Quiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def send_question(request, room_code):
    """Send a question to quiz participants"""
    try:
        quiz = get_object_or_404(Quiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to send questions to this quiz.'
            }, status=403)
        
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(QuizQuestion, id=question_id, created_by=request.user)
        
        # Get or create quiz session
        quiz_session, created = QuizSession.objects.get_or_create(quiz=quiz)
        
        # Send the question
        quiz_session.send_question(question)
        
        # Here you would typically send a WebSocket message to all participants
        # We'll implement this in the WebSocket consumer
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_question(request, room_code):
    """End the current question"""
    try:
        quiz = get_object_or_404(Quiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to control this quiz.'
            }, status=403)
        
        # Get quiz session
        quiz_session = get_object_or_404(QuizSession, quiz=quiz)
        
        # End current question
        quiz_session.end_current_question()
        
        # Here you would send WebSocket message to all participants
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def users_management(request):
    """User management page"""
    users = User.objects.all().order_by('-date_joined')[:50]  # Latest 50 users
    
    # Get user stats
    total_users = User.objects.count()
    active_users = User.objects.filter(last_login__gte=timezone.now() - timezone.timedelta(days=30)).count()
    admin_users = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).count()
    
    context = {
        'users': users,
        'total_users': total_users,
        'active_users': active_users,
        'admin_users': admin_users,
    }
    return render(request, 'admin_dashboard/users.html', context)


@admin_required
def analytics(request):
    """Analytics page"""
    # Get quiz statistics
    quiz_stats = {
        'total_quizzes': Quiz.objects.count(),
        'active_quizzes': Quiz.objects.filter(status='active').count(),
        'completed_quizzes': Quiz.objects.filter(status='completed').count(),
        'total_participants': QuizParticipant.objects.count(),
        'total_answers': QuizAnswer.objects.count(),
        'total_questions': QuizQuestion.objects.count(),
    }
    
    # Get recent quiz activity
    recent_quizzes = Quiz.objects.filter(
        started_at__isnull=False
    ).order_by('-started_at')[:10]
    
    # Get top performing participants
    top_participants = QuizParticipant.objects.annotate(
        quiz_count=Count('quiz')
    ).order_by('-total_score')[:10]
    
    context = {
        'quiz_stats': quiz_stats,
        'recent_quizzes': recent_quizzes,
        'top_participants': top_participants,
    }
    return render(request, 'admin_dashboard/analytics.html', context)


@admin_required
def settings(request):
    """Settings page"""
    context = {}
    return render(request, 'admin_dashboard/settings.html', context)


# API endpoints for real-time data
@admin_required
def api_quiz_stats(request, room_code):
    """Get real-time quiz statistics"""
    try:
        quiz = get_object_or_404(Quiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all()
        
        stats = {
            'participant_count': participants.count(),
            'active_participants': participants.filter(is_active=True).count(),
            'total_answers': QuizAnswer.objects.filter(quiz=quiz).count(),
            'current_question_responses': 0,
            'average_score': 0,
        }
        
        if participants.exists():
            stats['average_score'] = sum(p.total_score for p in participants) / participants.count()
        
        # Current question stats
        if quiz.current_question:
            current_answers = QuizAnswer.objects.filter(
                quiz=quiz, 
                question=quiz.current_question
            )
            stats['current_question_responses'] = current_answers.count()
            stats['correct_current_responses'] = current_answers.filter(is_correct=True).count()
        
        return JsonResponse({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_participants(request, room_code):
    """Get current participants list"""
    try:
        quiz = get_object_or_404(Quiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all().order_by('-total_score', 'name')
        
        participants_data = []
        for participant in participants:
            participants_data.append({
                'id': participant.id,
                'name': participant.name,
                'total_score': participant.total_score,
                'questions_answered': participant.questions_answered,
                'is_active': participant.is_active,
                'rank': participant.get_rank(),
                'joined_at': participant.joined_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'participants': participants_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_live_responses(request, room_code):
    """Get live responses for current question"""
    try:
        quiz = get_object_or_404(Quiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        if not quiz.current_question:
            return JsonResponse({
                'success': True,
                'responses': []
            })
        
        responses = QuizAnswer.objects.filter(
            quiz=quiz,
            question=quiz.current_question
        ).select_related('participant').order_by('-submitted_at')[:20]
        
        responses_data = []
        for response in responses:
            responses_data.append({
                'participant_name': response.participant.name,
                'answer_text': response.answer_text,
                'is_correct': response.is_correct,
                'time_taken': response.time_taken,
                'points_earned': response.points_earned,
                'submitted_at': response.submitted_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'responses': responses_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)
    


# WHERE IS THIS GAME VIEWS - Add these to admin_dashboard/views.py

# Add this import to the top of admin_dashboard/views.py
from where_is_this.models import WhereQuiz, WhereQuestion, WhereParticipant, WhereAnswer, WhereSession

@admin_required
def where_management(request):
    """Where is this game management page"""
    # Get recent questions
    questions = WhereQuestion.objects.filter(created_by=request.user).order_by('-created_at')[:20]
    
    # Get recent quizzes
    quizzes = WhereQuiz.objects.all().order_by('-created_at')[:20]  # Latest 20 quizzes
    
    # Get game statistics
    total_questions = WhereQuestion.objects.filter(is_active=True).count()
    user_questions = WhereQuestion.objects.filter(created_by=request.user, is_active=True).count()
    
    # Get recent game sessions
    recent_games = WhereQuiz.objects.filter(status='completed').order_by('-ended_at')[:10]
    
    # Get difficulty breakdown with default values
    difficulty_stats = WhereQuestion.objects.filter(is_active=True).values('difficulty').annotate(
        count=Count('id')
    )
    
    # Initialize with default values to avoid KeyError
    difficulty_counts = {
        'easy': 0,
        'medium': 0,
        'hard': 0
    }
    
    # Update with actual counts
    for stat in difficulty_stats:
        if stat['difficulty'] in difficulty_counts:
            difficulty_counts[stat['difficulty']] = stat['count']
    
    # Get player statistics
    total_games = WhereQuiz.objects.filter(status='completed').count()
    total_players = WhereParticipant.objects.values('name').distinct().count()
    
    # Get average accuracy
    avg_accuracy = WhereAnswer.objects.aggregate(
        avg_accuracy=Avg('accuracy_percentage')
    )['avg_accuracy'] or 0

    context = {
        'questions': questions,
        'quizzes': quizzes,
        'total_questions': total_questions,
        'user_questions': user_questions,
        'recent_games': recent_games,
        'difficulty_counts': difficulty_counts,
        'total_games': total_games,
        'total_players': total_players,
        'average_accuracy': round(avg_accuracy, 1),
    }

    return render(request, 'admin_dashboard/where_management.html', context)


@admin_required
def where_monitor(request, room_code):
    """Real-time where quiz monitoring page"""
    quiz = get_object_or_404(WhereQuiz, room_code=room_code)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:where_management')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    available_questions = WhereQuestion.objects.filter(created_by=request.user).order_by('-created_at')
    
    # Get or create quiz session
    quiz_session, created = WhereSession.objects.get_or_create(quiz=quiz)
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'available_questions': available_questions,
        'quiz_session': quiz_session,
    }
    return render(request, 'admin_dashboard/where_monitor.html', context)


@admin_required
@require_POST
def create_where_quiz(request):
    """Create a new where quiz via AJAX"""
    try:
        quiz = WhereQuiz.objects.create(
            title="Where is this?",
            creator=request.user,
            status='waiting'
        )
        
        # Create associated quiz session
        WhereSession.objects.create(quiz=quiz)
        
        return JsonResponse({
            'success': True,
            'room_code': quiz.room_code,
            'quiz_id': quiz.id
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def add_where_question(request):
    """Add a new where question via AJAX"""
    try:
        question_text = request.POST.get('question_text', '').strip()
        difficulty = request.POST.get('difficulty', 'medium')
        time_limit = int(request.POST.get('time_limit', 60))
        points = int(request.POST.get('points', 100))
        perfect_distance = float(request.POST.get('perfect_distance', 10))
        good_distance = float(request.POST.get('good_distance', 100))
        fair_distance = float(request.POST.get('fair_distance', 500))
        poor_distance = float(request.POST.get('poor_distance', 2000))
        latitude = float(request.POST.get('latitude'))
        longitude = float(request.POST.get('longitude'))
        hint_text = request.POST.get('hint_text', '').strip()
        explanation = request.POST.get('explanation', '').strip()
        
        # Handle image upload
        image = request.FILES.get('image')
        
        # Validate required fields
        if not question_text:
            return JsonResponse({
                'success': False,
                'error': 'Question text is required.'
            }, status=400)
        
        if latitude is None or longitude is None:
            return JsonResponse({
                'success': False,
                'error': 'Location coordinates are required.'
            }, status=400)
        
        # Validate difficulty
        if difficulty not in ['easy', 'medium', 'hard']:
            return JsonResponse({
                'success': False,
                'error': 'Invalid difficulty level.'
            }, status=400)
        
        # Validate coordinates
        if not (-90 <= latitude <= 90) or not (-180 <= longitude <= 180):
            return JsonResponse({
                'success': False,
                'error': 'Invalid coordinates provided.'
            }, status=400)
        
        # Create question
        question = WhereQuestion.objects.create(
            question_text=question_text,
            difficulty=difficulty,
            time_limit=time_limit,
            points=points,
            perfect_distance=perfect_distance,
            good_distance=good_distance,
            fair_distance=fair_distance,
            poor_distance=poor_distance,
            correct_latitude=latitude,
            correct_longitude=longitude,
            hint_text=hint_text if hint_text else None,
            explanation=explanation if explanation else None,
            image=image,
            created_by=request.user
        )
        
        return JsonResponse({
            'success': True,
            'question_id': question.id,
            'message': 'Location question added successfully!'
        })
        
    except ValueError as e:
        return JsonResponse({
            'success': False,
            'error': 'Invalid numeric values provided.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
@require_POST
def delete_where_question(request):
    """Delete a where question via AJAX"""
    try:
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(WhereQuestion, id=question_id, created_by=request.user)
        
        # Check if question has been used in games
        if WhereAnswer.objects.filter(question=question).exists():
            # Soft delete - just deactivate
            question.is_active = False
            question.save()
            message = 'Question deactivated (it has been used in games).'
        else:
            # Hard delete
            question.delete()
            message = 'Question deleted successfully.'
        
        return JsonResponse({
            'success': True,
            'message': message
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
@require_POST
def end_where_quiz(request):
    """End a where quiz via AJAX"""
    try:
        data = json.loads(request.body)
        quiz_id = data.get('quiz_id')
        
        quiz = get_object_or_404(WhereQuiz, id=quiz_id)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def start_where_quiz(request, room_code):
    """Start a where quiz"""
    try:
        quiz = get_object_or_404(WhereQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to start this quiz.'
            }, status=403)
        
        quiz.start_quiz()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_where_quiz_by_room_code(request, room_code):
    """End a where quiz by room code"""
    try:
        quiz = get_object_or_404(WhereQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def send_where_question(request, room_code):
    """Send a question to where quiz participants"""
    try:
        quiz = get_object_or_404(WhereQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to send questions to this quiz.'
            }, status=403)
        
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(WhereQuestion, id=question_id, created_by=request.user)
        
        # Get or create quiz session
        quiz_session, created = WhereSession.objects.get_or_create(quiz=quiz)
        
        # Send the question
        quiz_session.send_question(question)
        
        # Here you would typically send a WebSocket message to all participants
        # We'll implement this in the WebSocket consumer
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_where_question(request, room_code):
    """End the current where question"""
    try:
        quiz = get_object_or_404(WhereQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to control this quiz.'
            }, status=403)
        
        # Get quiz session
        quiz_session = get_object_or_404(WhereSession, quiz=quiz)
        
        # End current question
        quiz_session.end_current_question()
        
        # Here you would send WebSocket message to all participants
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


# API endpoints for real-time data
@admin_required
def api_where_quiz_stats(request, room_code):
    """Get real-time where quiz statistics"""
    try:
        quiz = get_object_or_404(WhereQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all()
        
        stats = {
            'participant_count': participants.count(),
            'active_participants': participants.filter(is_active=True).count(),
            'total_answers': WhereAnswer.objects.filter(quiz=quiz).count(),
            'current_question_responses': 0,
            'average_score': 0,
            'average_accuracy': 0,
            'average_distance': 0,
        }
        
        if participants.exists():
            stats['average_score'] = sum(p.total_score for p in participants) / participants.count()
            
        # Get all answers for this quiz
        all_answers = WhereAnswer.objects.filter(quiz=quiz)
        if all_answers.exists():
            stats['average_accuracy'] = sum(a.accuracy_percentage for a in all_answers) / all_answers.count()
            stats['average_distance'] = sum(a.distance_km for a in all_answers) / all_answers.count()
        
        # Current question stats
        if quiz.current_question:
            current_answers = WhereAnswer.objects.filter(
                quiz=quiz, 
                question=quiz.current_question
            )
            stats['current_question_responses'] = current_answers.count()
            if current_answers.exists():
                stats['current_question_avg_accuracy'] = sum(a.accuracy_percentage for a in current_answers) / current_answers.count()
                stats['current_question_avg_distance'] = sum(a.distance_km for a in current_answers) / current_answers.count()
        
        return JsonResponse({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_where_participants(request, room_code):
    """Get current where participants list"""
    try:
        quiz = get_object_or_404(WhereQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all().order_by('-total_score', 'name')
        
        participants_data = []
        for participant in participants:
            participants_data.append({
                'id': participant.id,
                'name': participant.name,
                'total_score': participant.total_score,
                'questions_answered': participant.questions_answered,
                'is_active': participant.is_active,
                'rank': participant.get_rank(),
                'average_accuracy': participant.get_average_accuracy(),
                'joined_at': participant.joined_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'participants': participants_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_where_live_responses(request, room_code):
    """Get live responses for current where question"""
    try:
        quiz = get_object_or_404(WhereQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        if not quiz.current_question:
            return JsonResponse({
                'success': True,
                'responses': []
            })
        
        responses = WhereAnswer.objects.filter(
            quiz=quiz,
            question=quiz.current_question
        ).select_related('participant').order_by('-submitted_at')[:20]
        
        responses_data = []
        for response in responses:
            responses_data.append({
                'participant_name': response.participant.name,
                'points_earned': response.points_earned,
                'distance_km': response.distance_km,
                'formatted_distance': response.get_formatted_distance(),
                'accuracy_percentage': response.accuracy_percentage,
                'accuracy_category': response.get_accuracy_category(),
                'time_taken': response.time_taken,
                'submitted_at': response.submitted_at.isoformat(),
                'user_latitude': response.user_latitude,
                'user_longitude': response.user_longitude,
            })
        
        return JsonResponse({
            'success': True,
            'responses': responses_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def where_game_details(request, quiz_id):
    """View detailed results of a specific where quiz"""
    quiz = get_object_or_404(WhereQuiz, id=quiz_id)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:where_management')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    answers = WhereAnswer.objects.filter(quiz=quiz).select_related('question', 'participant').order_by('submitted_at')
    
    # Calculate quiz statistics
    quiz_stats = {
        'total_participants': participants.count(),
        'total_questions': quiz.session.total_questions_sent if hasattr(quiz, 'session') else 0,
        'total_answers': answers.count(),
        'average_score': 0,
        'average_accuracy': 0,
        'average_distance': 0,
    }
    
    if participants.exists():
        quiz_stats['average_score'] = sum(p.total_score for p in participants) / participants.count()
    
    if answers.exists():
        quiz_stats['average_accuracy'] = sum(a.accuracy_percentage for a in answers) / answers.count()
        quiz_stats['average_distance'] = sum(a.distance_km for a in answers) / answers.count()
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'answers': answers,
        'quiz_stats': quiz_stats,
    }
    
    return render(request, 'admin_dashboard/where_game_details.html', context)


@admin_required
def api_where_stats(request):
    """Get where game statistics for dashboard"""
    try:
        # Basic stats
        total_questions = WhereQuestion.objects.filter(is_active=True).count()
        total_games = WhereQuiz.objects.filter(status='completed').count()
        total_players = WhereParticipant.objects.values('name').distinct().count()
        
        # Difficulty breakdown
        difficulty_stats = WhereQuiz.objects.filter(status='completed').annotate(
            avg_score=Avg('participants__total_score'),
            avg_accuracy=Avg('where_answers__accuracy_percentage')
        ).values('avg_score', 'avg_accuracy')
        
        # Recent activity
        recent_games = WhereQuiz.objects.filter(status='completed').order_by('-ended_at')[:5]
        
        # Top scores
        top_scores = WhereParticipant.objects.filter(quiz__status='completed').order_by('-total_score')[:5]
        
        # Average stats
        avg_stats = WhereAnswer.objects.aggregate(
            avg_accuracy=Avg('accuracy_percentage'),
            avg_distance=Avg('distance_km')
        )
        
        return JsonResponse({
            'success': True,
            'stats': {
                'total_questions': total_questions,
                'total_games': total_games,
                'total_players': total_players,
                'recent_games': [
                    {
                        'id': game.id,
                        'title': game.title,
                        'room_code': game.room_code,
                        'participant_count': game.get_participant_count(),
                        'ended_at': game.ended_at.isoformat() if game.ended_at else None,
                    }
                    for game in recent_games
                ],
                'top_scores': [
                    {
                        'participant_name': participant.name,
                        'quiz_room_code': participant.quiz.room_code,
                        'total_score': participant.total_score,
                        'average_accuracy': participant.get_average_accuracy(),
                    }
                    for participant in top_scores
                ],
                'average_accuracy': round(avg_stats['avg_accuracy'] or 0, 1),
                'average_distance': round(avg_stats['avg_distance'] or 0, 1),
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
def api_where_questions(request):
    """Get paginated list of where questions"""
    try:
        difficulty = request.GET.get('difficulty', 'all')
        page = int(request.GET.get('page', 1))
        per_page = 20
        
        questions = WhereQuestion.objects.filter(created_by=request.user)
        
        if difficulty != 'all':
            questions = questions.filter(difficulty=difficulty)
        
        questions = questions.order_by('-created_at')
        
        # Paginate
        start = (page - 1) * per_page
        end = start + per_page
        paginated_questions = questions[start:end]
        
        return JsonResponse({
            'success': True,
            'questions': [
                {
                    'id': q.id,
                    'question_text': q.question_text,
                    'difficulty': q.difficulty,
                    'correct_latitude': q.correct_latitude,
                    'correct_longitude': q.correct_longitude,
                    'points': q.points,
                    'time_limit': q.time_limit,
                    'perfect_distance': q.perfect_distance,
                    'has_image': bool(q.image),
                    'is_active': q.is_active,
                    'created_at': q.created_at.isoformat(),
                    'used_count': WhereAnswer.objects.filter(question=q).count(),
                }
                for q in paginated_questions
            ],
            'total_count': questions.count(),
            'has_next': end < questions.count(),
            'page': page,
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# ASSIGN GAMES VIEWS 

# Add these imports to the top of admin_dashboard/views.py
from Assign.models import AssignQuiz, AssignQuestion, AssignParticipant, AssignAnswer, AssignSession

# Add these view functions to admin_dashboard/views.py

@admin_required
def assign_management(request):
    """Assign drag & drop quiz management page"""
    quizzes = AssignQuiz.objects.all().order_by('-created_at')[:20]  # Latest 20 quizzes
    total_questions = AssignQuestion.objects.count()
    
    context = {
        'quizzes': quizzes,
        'total_questions': total_questions,
    }
    return render(request, 'admin_dashboard/assign_management.html', context)


@admin_required
def assign_monitor(request, room_code):
    """Real-time assign quiz monitoring page"""
    quiz = get_object_or_404(AssignQuiz, room_code=room_code)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:assign_management')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    available_questions = AssignQuestion.objects.filter(created_by=request.user).order_by('-created_at')
    
    # Get or create quiz session
    quiz_session, created = AssignSession.objects.get_or_create(quiz=quiz)
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'available_questions': available_questions,
        'quiz_session': quiz_session,
    }
    return render(request, 'admin_dashboard/assign_monitor.html', context)


@admin_required
@require_POST
def create_assign_quiz(request):
    """Create a new assign quiz via AJAX"""
    try:
        quiz = AssignQuiz.objects.create(
            title="Drag & Drop Quiz",
            creator=request.user,
            status='waiting'
        )
        
        # Create associated quiz session
        AssignSession.objects.create(quiz=quiz)
        
        return JsonResponse({
            'success': True,
            'room_code': quiz.room_code,
            'quiz_id': quiz.id
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def add_assign_question(request):
    """Add a new assign question via AJAX"""
    try:
        data = json.loads(request.body)
        
        question_text = data.get('question_text', '').strip()
        points = int(data.get('points', 10))
        time_limit = int(data.get('time_limit', 60))
        left_items = data.get('left_items', [])
        right_items = data.get('right_items', [])
        correct_matches = data.get('correct_matches', {})
        explanation = data.get('explanation', '').strip()
        
        # Validate required fields
        if not question_text or not left_items or not right_items or not correct_matches:
            return JsonResponse({
                'success': False,
                'error': 'Question text, items, and correct matches are required.'
            }, status=400)
        
        # Validate that left and right items have same count
        if len(left_items) != len(right_items):
            return JsonResponse({
                'success': False,
                'error': 'Left and right items must have the same number of items.'
            }, status=400)
        
        # Create question
        question = AssignQuestion.objects.create(
            question_text=question_text,
            points=points,
            time_limit=time_limit,
            left_items=left_items,
            right_items=right_items,
            correct_matches=correct_matches,
            explanation=explanation,
            created_by=request.user
        )
        
        return JsonResponse({
            'success': True,
            'question_id': question.id
        })
        
    except ValueError as e:
        return JsonResponse({
            'success': False,
            'error': 'Invalid numeric values provided.'
        }, status=400)
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_assign_quiz(request):
    """End an assign quiz via AJAX"""
    try:
        data = json.loads(request.body)
        quiz_id = data.get('quiz_id')
        
        quiz = get_object_or_404(AssignQuiz, id=quiz_id)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def start_assign_quiz(request, room_code):
    """Start an assign quiz"""
    try:
        quiz = get_object_or_404(AssignQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to start this quiz.'
            }, status=403)
        
        quiz.start_quiz()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_assign_quiz_by_room_code(request, room_code):
    """End an assign quiz by room code"""
    try:
        quiz = get_object_or_404(AssignQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def send_assign_question(request, room_code):
    """Send a question to assign quiz participants"""
    try:
        quiz = get_object_or_404(AssignQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to send questions to this quiz.'
            }, status=403)
        
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(AssignQuestion, id=question_id, created_by=request.user)
        
        # Get or create quiz session
        quiz_session, created = AssignSession.objects.get_or_create(quiz=quiz)
        
        # Send the question
        quiz_session.send_question(question)
        
        # Here you would typically send a WebSocket message to all participants
        # We'll implement this in the WebSocket consumer
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_assign_question(request, room_code):
    """End the current assign question"""
    try:
        quiz = get_object_or_404(AssignQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to control this quiz.'
            }, status=403)
        
        # Get quiz session
        quiz_session = get_object_or_404(AssignSession, quiz=quiz)
        
        # End current question
        quiz_session.end_current_question()
        
        # Here you would send WebSocket message to all participants
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


# API endpoints for real-time data
@admin_required
def api_assign_quiz_stats(request, room_code):
    """Get real-time assign quiz statistics"""
    try:
        quiz = get_object_or_404(AssignQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all()
        
        stats = {
            'participant_count': participants.count(),
            'active_participants': participants.filter(is_active=True).count(),
            'total_answers': AssignAnswer.objects.filter(quiz=quiz).count(),
            'current_question_responses': 0,
            'average_score': 0,
        }
        
        if participants.exists():
            stats['average_score'] = sum(p.total_score for p in participants) / participants.count()
        
        # Current question stats
        if quiz.current_question:
            current_answers = AssignAnswer.objects.filter(
                quiz=quiz, 
                question=quiz.current_question
            )
            stats['current_question_responses'] = current_answers.count()
            stats['average_current_score'] = sum(a.points_earned for a in current_answers) / max(1, current_answers.count())
        
        return JsonResponse({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_assign_participants(request, room_code):
    """Get current assign participants list"""
    try:
        quiz = get_object_or_404(AssignQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all().order_by('-total_score', 'name')
        
        participants_data = []
        for participant in participants:
            participants_data.append({
                'id': participant.id,
                'name': participant.name,
                'total_score': participant.total_score,
                'questions_answered': participant.questions_answered,
                'is_active': participant.is_active,
                'rank': participant.get_rank(),
                'joined_at': participant.joined_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'participants': participants_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_assign_live_responses(request, room_code):
    """Get live responses for current assign question"""
    try:
        quiz = get_object_or_404(AssignQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        if not quiz.current_question:
            return JsonResponse({
                'success': True,
                'responses': []
            })
        
        responses = AssignAnswer.objects.filter(
            quiz=quiz,
            question=quiz.current_question
        ).select_related('participant').order_by('-submitted_at')[:20]
        
        responses_data = []
        for response in responses:
            responses_data.append({
                'participant_name': response.participant.name,
                'points_earned': response.points_earned,
                'correct_matches': response.get_correct_matches_count(),
                'total_matches': response.get_total_matches_count(),
                'time_taken': response.time_taken,
                'accuracy': response.get_accuracy_percentage(),
                'submitted_at': response.submitted_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'responses': responses_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)
    


# ESTIMATION GAME VIEWS 

from Estimation.models import EstimationQuestion, EstimationSession, EstimationAnswer


@admin_required
def estimation_management(request):
    """Estimation game management page"""
    # Get recent questions
    questions = EstimationQuestion.objects.filter(created_by=request.user).order_by('-created_at')[:20]
    
    # Get game statistics
    total_questions = EstimationQuestion.objects.filter(is_active=True).count()
    user_questions = EstimationQuestion.objects.filter(created_by=request.user, is_active=True).count()
    
    # Get recent game sessions
    recent_games = EstimationSession.objects.filter(status='completed').order_by('-completed_at')[:10]
    
    # Get difficulty breakdown with default values
    difficulty_stats = EstimationQuestion.objects.filter(is_active=True).values('difficulty').annotate(
        count=Count('id')
    )
    
    # Initialize with default values to avoid KeyError
    difficulty_counts = {
        'easy': 0,
        'medium': 0,
        'hard': 0
    }
    
    # Update with actual counts
    for stat in difficulty_stats:
        if stat['difficulty'] in difficulty_counts:
            difficulty_counts[stat['difficulty']] = stat['count']
    
    # Get player statistics
    total_games = EstimationSession.objects.filter(status='completed').count()
    total_players = EstimationSession.objects.values('player_name').distinct().count()
    
    # Get average accuracy
    from django.db.models import Avg
    avg_accuracy = EstimationAnswer.objects.aggregate(avg_accuracy=Avg('accuracy_percentage'))['avg_accuracy'] or 0
    
    context = {
        'questions': questions,
        'total_questions': total_questions,
        'user_questions': user_questions,
        'recent_games': recent_games,
        'difficulty_counts': difficulty_counts,
        'total_games': total_games,
        'total_players': total_players,
        'average_accuracy': round(avg_accuracy, 1),
    }

    return render(request, 'admin_dashboard/estimation_management.html', context)


@admin_required
@require_POST
def add_estimation_question(request):
    """Add a new estimation question via AJAX"""
    try:
        data = json.loads(request.body)
        
        question_text = data.get('question_text', '').strip()
        correct_answer = float(data.get('correct_answer'))
        unit = data.get('unit', 'number')
        difficulty = data.get('difficulty', 'medium')
        max_points = int(data.get('max_points', 100))
        tolerance_percentage = float(data.get('tolerance_percentage', 10.0))
        hint_text = data.get('hint_text', '').strip()
        explanation = data.get('explanation', '').strip()
        
        # Validate required fields
        if not question_text:
            return JsonResponse({
                'success': False,
                'error': 'Question text is required.'
            }, status=400)
        
        # Validate difficulty
        if difficulty not in ['easy', 'medium', 'hard']:
            return JsonResponse({
                'success': False,
                'error': 'Invalid difficulty level.'
            }, status=400)
        
        # Validate tolerance percentage
        if not (1.0 <= tolerance_percentage <= 50.0):
            return JsonResponse({
                'success': False,
                'error': 'Tolerance percentage must be between 1% and 50%.'
            }, status=400)
        
        # Create question
        question = EstimationQuestion.objects.create(
            question_text=question_text,
            correct_answer=correct_answer,
            unit=unit,
            difficulty=difficulty,
            max_points=max_points,
            tolerance_percentage=tolerance_percentage,
            hint_text=hint_text if hint_text else None,
            explanation=explanation if explanation else None,
            created_by=request.user
        )
        
        return JsonResponse({
            'success': True,
            'question_id': question.id,
            'message': 'Question added successfully!'
        })
        
    except ValueError as e:
        return JsonResponse({
            'success': False,
            'error': 'Invalid numeric values provided.'
        }, status=400)
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
@require_POST
def delete_estimation_question(request):
    """Delete an estimation question via AJAX"""
    try:
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(EstimationQuestion, id=question_id, created_by=request.user)
        
        # Check if question has been used in games
        if EstimationAnswer.objects.filter(question=question).exists():
            # Soft delete - just deactivate
            question.is_active = False
            question.save()
            message = 'Question deactivated (it has been used in games).'
        else:
            # Hard delete
            question.delete()
            message = 'Question deleted successfully.'
        
        return JsonResponse({
            'success': True,
            'message': message
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
def estimation_game_details(request, session_id):
    """View detailed results of a specific estimation game session"""
    session = get_object_or_404(EstimationSession, session_id=session_id)
    answers = EstimationAnswer.objects.filter(session=session).select_related('question').order_by('question_order')
    
    context = {
        'session': session,
        'answers': answers,
    }
    
    return render(request, 'admin_dashboard/estimation_game_details.html', context)


@admin_required
def api_estimation_stats(request):
    """Get estimation game statistics for dashboard"""
    try:
        # Basic stats
        total_questions = EstimationQuestion.objects.filter(is_active=True).count()
        total_games = EstimationSession.objects.filter(status='completed').count()
        total_players = EstimationSession.objects.values('player_name').distinct().count()
        
        # Difficulty breakdown
        difficulty_stats = EstimationSession.objects.filter(status='completed').values('difficulty').annotate(
            count=Count('id'),
            avg_score=Avg('total_score'),
            avg_accuracy=Avg('answers__accuracy_percentage')
        )
        
        # Recent activity
        recent_games = EstimationSession.objects.filter(status='completed').order_by('-completed_at')[:5]
        
        # Top scores
        top_scores = EstimationSession.objects.filter(status='completed').order_by('-total_score')[:5]
        
        # Average stats
        avg_stats = EstimationSession.objects.filter(status='completed').aggregate(
            avg_score=Avg('total_score')
        )
        avg_accuracy = EstimationAnswer.objects.aggregate(
            avg_accuracy=Avg('accuracy_percentage')
        )['avg_accuracy'] or 0
        
        return JsonResponse({
            'success': True,
            'stats': {
                'total_questions': total_questions,
                'total_games': total_games,
                'total_players': total_players,
                'difficulty_breakdown': list(difficulty_stats),
                'recent_games': [
                    {
                        'id': str(game.session_id),
                        'player_name': game.player_name,
                        'difficulty': game.difficulty,
                        'total_score': game.total_score,
                        'accuracy': game.get_accuracy_percentage(),
                        'completed_at': game.completed_at.isoformat() if game.completed_at else None,
                        'duration': game.get_duration_formatted(),
                    }
                    for game in recent_games
                ],
                'top_scores': [
                    {
                        'player_name': game.player_name,
                        'difficulty': game.difficulty,
                        'total_score': game.total_score,
                        'accuracy': game.get_accuracy_percentage(),
                    }
                    for game in top_scores
                ],
                'average_score': round(avg_stats['avg_score'] or 0, 1),
                'average_accuracy': round(avg_accuracy, 1),
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
def api_estimation_questions(request):
    """Get paginated list of estimation questions"""
    try:
        difficulty = request.GET.get('difficulty', 'all')
        page = int(request.GET.get('page', 1))
        per_page = 20
        
        questions = EstimationQuestion.objects.filter(created_by=request.user)
        
        if difficulty != 'all':
            questions = questions.filter(difficulty=difficulty)
        
        questions = questions.order_by('-created_at')
        
        # Paginate
        start = (page - 1) * per_page
        end = start + per_page
        paginated_questions = questions[start:end]
        
        return JsonResponse({
            'success': True,
            'questions': [
                {
                    'id': q.id,
                    'question_text': q.question_text,
                    'correct_answer': q.correct_answer,
                    'unit': q.get_unit_display_text(),
                    'unit_name': q.get_unit_display(),
                    'difficulty': q.difficulty,
                    'max_points': q.max_points,
                    'tolerance_percentage': q.tolerance_percentage,
                    'is_active': q.is_active,
                    'created_at': q.created_at.isoformat(),
                    'used_count': EstimationAnswer.objects.filter(question=q).count(),
                }
                for q in paginated_questions
            ],
            'total_count': questions.count(),
            'has_next': end < questions.count(),
            'page': page,
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)





# Add this import to the top of admin_dashboard/views.py
from Estimation.models import EstimationQuiz, EstimationQuestion, EstimationParticipant, EstimationAnswer, EstimationSession

# Add these view functions to admin_dashboard/views.py

@admin_required
def estimation_management(request):
    """Estimation game management page"""
    # Get recent questions
    questions = EstimationQuestion.objects.filter(created_by=request.user).order_by('-created_at')[:20]
    
    # Get game statistics
    total_questions = EstimationQuestion.objects.filter(is_active=True).count()
    user_questions = EstimationQuestion.objects.filter(created_by=request.user, is_active=True).count()
    
    # Get recent game sessions - use EstimationQuiz and ensure sessions exist
    recent_games = EstimationQuiz.objects.filter(
        status='completed',
        session__isnull=False
    ).select_related('session').order_by('-ended_at')[:10]
    
    # Get difficulty breakdown with default values
    difficulty_stats = EstimationQuestion.objects.filter(is_active=True).values('difficulty').annotate(
        count=Count('id')
    )
    
    # Initialize with default values to avoid KeyError
    difficulty_counts = {
        'easy': 0,
        'medium': 0,
        'hard': 0
    }
    
    # Update with actual counts
    for stat in difficulty_stats:
        if stat['difficulty'] in difficulty_counts:
            difficulty_counts[stat['difficulty']] = stat['count']
    
    # Get player statistics
    total_games = EstimationQuiz.objects.filter(status='completed').count()
    total_players = EstimationParticipant.objects.values('name').distinct().count()
    
    # Get average accuracy - calculate in Python since it's a method, not a field
    all_answers = EstimationAnswer.objects.all()
    if all_answers.exists():
        total_accuracy = sum(answer.get_accuracy_percentage() for answer in all_answers)
        avg_accuracy = total_accuracy / all_answers.count()
    else:
        avg_accuracy = 0

    context = {
        'questions': questions,
        'total_questions': total_questions,
        'user_questions': user_questions,
        'recent_games': recent_games,
        'difficulty_counts': difficulty_counts,
        'total_games': total_games,
        'total_players': total_players,
        'average_accuracy': round(avg_accuracy, 1),
    }

    return render(request, 'admin_dashboard/estimation_management.html', context)


@admin_required
@require_POST
def create_estimation_quiz(request):
    """Create a new estimation quiz via AJAX"""
    try:
        quiz = EstimationQuiz.objects.create(
            title="Estimation Quiz",
            creator=request.user,
            status='waiting'
        )
        
        # Create associated quiz session
        EstimationSession.objects.create(quiz=quiz)
        
        return JsonResponse({
            'success': True,
            'room_code': quiz.room_code,
            'quiz_id': quiz.id
        })
    except Exception as e:
         return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)

@admin_required
def estimation_game_details(request, quiz_id):
    """View detailed results of a specific estimation quiz"""
    quiz = get_object_or_404(EstimationQuiz, id=quiz_id)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:estimation_management')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    answers = EstimationAnswer.objects.filter(quiz=quiz).select_related('question', 'participant').order_by('submitted_at')
    
    # Calculate quiz statistics
    quiz_stats = {
        'total_participants': participants.count(),
        'total_questions': quiz.session.total_questions_sent if hasattr(quiz, 'session') else 0,
        'total_answers': answers.count(),
        'average_score': 0,
        'average_accuracy': 0,
    }
    
    if participants.exists():
        total_scores = [p.total_score for p in participants]
        quiz_stats['average_score'] = sum(total_scores) / len(total_scores)
    
    if answers.exists():
        total_accuracy = sum(answer.get_accuracy_percentage() for answer in answers)
        quiz_stats['average_accuracy'] = total_accuracy / answers.count()
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'answers': answers,
        'quiz_stats': quiz_stats,
    }
    
    return render(request, 'admin_dashboard/estimation_game_details.html', context)


@admin_required
def estimation_monitor(request, room_code):
    """Real-time estimation quiz monitoring page"""
    quiz = get_object_or_404(EstimationQuiz, room_code=room_code)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:estimation_management')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    available_questions = EstimationQuestion.objects.filter(created_by=request.user, is_active=True).order_by('-created_at')
    
    # Get or create quiz session
    quiz_session, created = EstimationSession.objects.get_or_create(quiz=quiz)
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'available_questions': available_questions,
        'quiz_session': quiz_session,
    }
    return render(request, 'admin_dashboard/estimation_monitor.html', context)


@admin_required
@require_POST
def start_estimation_quiz(request, room_code):
    """Start an estimation quiz"""
    try:
        quiz = get_object_or_404(EstimationQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to start this quiz.'
            }, status=403)
        
        quiz.start_quiz()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_estimation_quiz(request):
    """End an estimation quiz via AJAX"""
    try:
        data = json.loads(request.body)
        quiz_id = data.get('quiz_id')
        
        quiz = get_object_or_404(EstimationQuiz, id=quiz_id)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_estimation_quiz_by_room_code(request, room_code):
    """End an estimation quiz by room code"""
    try:
        quiz = get_object_or_404(EstimationQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def send_estimation_question(request, room_code):
    """Send a question to estimation quiz participants"""
    try:
        quiz = get_object_or_404(EstimationQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to send questions to this quiz.'
            }, status=403)
        
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(EstimationQuestion, id=question_id, created_by=request.user, is_active=True)
        
        # Get or create quiz session
        quiz_session, created = EstimationSession.objects.get_or_create(quiz=quiz)
        
        # Send the question
        quiz_session.send_question(question)
        
        # Here you would typically send a WebSocket message to all participants
        # We'll implement this in the WebSocket consumer
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_estimation_question(request, room_code):
    """End the current estimation question"""
    try:
        quiz = get_object_or_404(EstimationQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to control this quiz.'
            }, status=403)
        
        # Get quiz session
        quiz_session = get_object_or_404(EstimationSession, quiz=quiz)
        
        # End current question
        quiz_session.end_current_question()
        
        # Here you would send WebSocket message to all participants
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


# API endpoints for real-time data
@admin_required
def api_estimation_quiz_stats(request, room_code):
    """Get real-time estimation quiz statistics"""
    try:
        quiz = get_object_or_404(EstimationQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all()
        
        stats = {
            'participant_count': participants.count(),
            'active_participants': participants.filter(is_active=True).count(),
            'total_answers': EstimationAnswer.objects.filter(quiz=quiz).count(),
            'current_question_responses': 0,
            'average_score': 0,
            'average_accuracy': 0,
        }
        
        if participants.exists():
            total_scores = [p.total_score for p in participants]
            stats['average_score'] = sum(total_scores) / len(total_scores)
            
        # Get all answers for this quiz to calculate accuracy
        all_answers = EstimationAnswer.objects.filter(quiz=quiz)
        if all_answers.exists():
            total_accuracy = sum(answer.get_accuracy_percentage() for answer in all_answers)
            stats['average_accuracy'] = total_accuracy / all_answers.count()
        
        # Current question stats
        if quiz.current_question:
            current_answers = EstimationAnswer.objects.filter(
                quiz=quiz, 
                question=quiz.current_question
            )
            stats['current_question_responses'] = current_answers.count()
            if current_answers.exists():
                current_accuracy = sum(answer.get_accuracy_percentage() for answer in current_answers)
                stats['current_question_avg_accuracy'] = current_accuracy / current_answers.count()
        
        return JsonResponse({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_estimation_participants(request, room_code):
    """Get current estimation participants list"""
    try:
        quiz = get_object_or_404(EstimationQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all().order_by('-total_score', 'name')
        
        participants_data = []
        for participant in participants:
            participants_data.append({
                'id': participant.id,
                'name': participant.name,
                'total_score': participant.total_score,
                'questions_answered': participant.questions_answered,
                'is_active': participant.is_active,
                'rank': participant.get_rank(),
                'average_accuracy': participant.get_average_accuracy(),
                'joined_at': participant.joined_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'participants': participants_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_estimation_live_responses(request, room_code):
    """Get live responses for current estimation question"""
    try:
        quiz = get_object_or_404(EstimationQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        if not quiz.current_question:
            return JsonResponse({
                'success': True,
                'responses': []
            })
        
        responses = EstimationAnswer.objects.filter(
            quiz=quiz,
            question=quiz.current_question
        ).select_related('participant').order_by('-submitted_at')[:20]
        
        responses_data = []
        for response in responses:
            responses_data.append({
                'participant_name': response.participant.name,
                'user_answer': response.user_answer,
                'formatted_answer': response.get_formatted_user_answer(),
                'points_earned': response.points_earned,
                'accuracy_percentage': response.get_accuracy_percentage(),
                'percentage_difference': response.get_percentage_difference(),
                'difference_indicator': response.get_difference_indicator(),
                'time_taken': response.time_taken,
                'submitted_at': response.submitted_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'responses': responses_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)




        # Add these imports to the top of admin_dashboard/views.py
from who_is_lying.models import WhoQuiz, WhoQuestion, WhoParticipant, WhoAnswer, WhoSession

# Add these view functions to admin_dashboard/views.py

@admin_required
def who_management(request):
    """Who is lying quiz management page"""
    quizzes = WhoQuiz.objects.all().order_by('-created_at')[:20]  # Latest 20 quizzes
    total_questions = WhoQuestion.objects.count()
    
    context = {
        'quizzes': quizzes,
        'total_questions': total_questions,
    }
    return render(request, 'admin_dashboard/who_management.html', context)


@admin_required
def who_monitor(request, room_code):
    """Real-time who is lying quiz monitoring page"""
    quiz = get_object_or_404(WhoQuiz, room_code=room_code)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:who_management')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    available_questions = WhoQuestion.objects.filter(created_by=request.user).order_by('-created_at')
    
    # Get or create quiz session
    quiz_session, created = WhoSession.objects.get_or_create(quiz=quiz)
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'available_questions': available_questions,
        'quiz_session': quiz_session,
    }
    return render(request, 'admin_dashboard/who_monitor.html', context)


@admin_required
@require_POST
def create_who_quiz(request):
    """Create a new who is lying quiz via AJAX"""
    try:
        quiz = WhoQuiz.objects.create(
            title="Who is Lying?",
            creator=request.user,
            status='waiting'
        )
        
        # Create associated quiz session
        WhoSession.objects.create(quiz=quiz)
        
        return JsonResponse({
            'success': True,
            'room_code': quiz.room_code,
            'quiz_id': quiz.id
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def add_who_question(request):
    """Add a new who is lying question via AJAX"""
    try:
        data = json.loads(request.body)
        
        statement = data.get('statement', '').strip()
        points = int(data.get('points', 10))
        time_limit = int(data.get('time_limit', 60))
        people = data.get('people', [])
        explanation = data.get('explanation', '').strip()
        
        # Validate required fields
        if not statement or not people:
            return JsonResponse({
                'success': False,
                'error': 'Statement and people are required.'
            }, status=400)
        
        # Validate people data
        if len(people) < 2:
            return JsonResponse({
                'success': False,
                'error': 'At least 2 people are required.'
            }, status=400)
        
        # Validate people structure
        for person in people:
            if not isinstance(person, dict) or 'name' not in person or 'is_lying' not in person:
                return JsonResponse({
                    'success': False,
                    'error': 'Invalid people data format.'
                }, status=400)
            
            if not person['name'].strip():
                return JsonResponse({
                    'success': False,
                    'error': 'All people must have names.'
                }, status=400)
        
        # Create question
        question = WhoQuestion.objects.create(
            statement=statement,
            points=points,
            time_limit=time_limit,
            people=people,
            explanation=explanation,
            created_by=request.user
        )
        
        return JsonResponse({
            'success': True,
            'question_id': question.id
        })
        
    except ValueError as e:
        return JsonResponse({
            'success': False,
            'error': 'Invalid numeric values provided.'
        }, status=400)
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_who_quiz(request):
    """End a who is lying quiz via AJAX"""
    try:
        data = json.loads(request.body)
        quiz_id = data.get('quiz_id')
        
        quiz = get_object_or_404(WhoQuiz, id=quiz_id)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def start_who_quiz(request, room_code):
    """Start a who is lying quiz"""
    try:
        quiz = get_object_or_404(WhoQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to start this quiz.'
            }, status=403)
        
        quiz.start_quiz()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_who_quiz_by_room_code(request, room_code):
    """End a who is lying quiz by room code"""
    try:
        quiz = get_object_or_404(WhoQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def send_who_question(request, room_code):
    """Send a question to who is lying quiz participants"""
    try:
        quiz = get_object_or_404(WhoQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to send questions to this quiz.'
            }, status=403)
        
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(WhoQuestion, id=question_id, created_by=request.user)
        
        # Get or create quiz session
        quiz_session, created = WhoSession.objects.get_or_create(quiz=quiz)
        
        # Send the question
        quiz_session.send_question(question)
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_who_question(request, room_code):
    """End the current who is lying question"""
    try:
        quiz = get_object_or_404(WhoQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to control this quiz.'
            }, status=403)
        
        # Get quiz session
        quiz_session = get_object_or_404(WhoSession, quiz=quiz)
        
        # End current question
        quiz_session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def who_game_details(request, quiz_id):
    """View detailed results of a specific who is lying quiz"""
    quiz = get_object_or_404(WhoQuiz, id=quiz_id)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:who_management')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    answers = WhoAnswer.objects.filter(quiz=quiz).select_related('question', 'participant').order_by('submitted_at')
    
    # Calculate quiz statistics
    quiz_stats = {
        'total_participants': participants.count(),
        'total_questions': quiz.session.total_questions_sent if hasattr(quiz, 'session') else 0,
        'total_answers': answers.count(),
        'average_score': 0,
        'average_accuracy': 0,
    }
    
    if participants.exists():
        total_scores = [p.total_score for p in participants]
        quiz_stats['average_score'] = sum(total_scores) / len(total_scores)
    
    if answers.exists():
        total_accuracy = sum(answer.get_accuracy_percentage() for answer in answers)
        quiz_stats['average_accuracy'] = total_accuracy / answers.count()
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'answers': answers,
        'quiz_stats': quiz_stats,
    }
    
    return render(request, 'admin_dashboard/who_game_details.html', context)


# API endpoints for real-time data
@admin_required
def api_who_quiz_stats(request, room_code):
    """Get real-time who is lying quiz statistics"""
    try:
        quiz = get_object_or_404(WhoQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all()
        
        stats = {
            'participant_count': participants.count(),
            'active_participants': participants.filter(is_active=True).count(),
            'total_answers': WhoAnswer.objects.filter(quiz=quiz).count(),
            'current_question_responses': 0,
            'average_score': 0,
            'average_accuracy': 0,
        }
        
        if participants.exists():
            total_scores = [p.total_score for p in participants]
            stats['average_score'] = sum(total_scores) / len(total_scores)
            
        # Get all answers for this quiz to calculate accuracy
        all_answers = WhoAnswer.objects.filter(quiz=quiz)
        if all_answers.exists():
            total_accuracy = sum(answer.get_accuracy_percentage() for answer in all_answers)
            stats['average_accuracy'] = total_accuracy / all_answers.count()
        
        # Current question stats
        if quiz.current_question:
            current_answers = WhoAnswer.objects.filter(
                quiz=quiz, 
                question=quiz.current_question
            )
            stats['current_question_responses'] = current_answers.count()
            if current_answers.exists():
                current_accuracy = sum(answer.get_accuracy_percentage() for answer in current_answers)
                stats['current_question_avg_accuracy'] = current_accuracy / current_answers.count()
        
        return JsonResponse({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_who_participants(request, room_code):
    """Get current who is lying participants list"""
    try:
        quiz = get_object_or_404(WhoQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all().order_by('-total_score', 'name')
        
        participants_data = []
        for participant in participants:
            participants_data.append({
                'id': participant.id,
                'name': participant.name,
                'total_score': participant.total_score,
                'questions_answered': participant.questions_answered,
                'is_active': participant.is_active,
                'rank': participant.get_rank(),
                'average_accuracy': participant.get_average_accuracy(),
                'joined_at': participant.joined_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'participants': participants_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_who_live_responses(request, room_code):
    """Get live responses for current who is lying question"""
    try:
        quiz = get_object_or_404(WhoQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        if not quiz.current_question:
            return JsonResponse({
                'success': True,
                'responses': []
            })
        
        responses = WhoAnswer.objects.filter(
            quiz=quiz,
            question=quiz.current_question
        ).select_related('participant').order_by('-submitted_at')[:20]
        
        responses_data = []
        for response in responses:
            # Get analysis for this response
            analysis = response.get_detailed_analysis()
            selected_liars_names = response.get_selected_liars_names()
            
            responses_data.append({
                'participant_name': response.participant.name,
                'points_earned': response.points_earned,
                'correct_identifications': response.get_correct_identifications_count(),
                'total_people': response.get_total_people_count(),
                'selected_liars_names': selected_liars_names,
                'time_taken': response.time_taken,
                'accuracy': response.get_accuracy_percentage(),
                'submitted_at': response.submitted_at.isoformat(),
                'analysis': analysis
            })
        
        return JsonResponse({
            'success': True,
            'responses': responses_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_who_stats(request):
    """Get who is lying game statistics for dashboard"""
    try:
        # Basic stats
        total_questions = WhoQuestion.objects.count()
        total_games = WhoQuiz.objects.filter(status='completed').count()
        total_players = WhoParticipant.objects.values('name').distinct().count()
        
        # Recent activity
        recent_games = WhoQuiz.objects.filter(status='completed').order_by('-ended_at')[:5]
        
        # Top scores
        top_scores = WhoParticipant.objects.filter(quiz__status='completed').order_by('-total_score')[:5]
        
        # Average stats
        all_answers = WhoAnswer.objects.all()
        avg_accuracy = 0
        if all_answers.exists():
            total_accuracy = sum(answer.get_accuracy_percentage() for answer in all_answers)
            avg_accuracy = total_accuracy / all_answers.count()
        
        return JsonResponse({
            'success': True,
            'stats': {
                'total_questions': total_questions,
                'total_games': total_games,
                'total_players': total_players,
                'recent_games': [
                    {
                        'id': game.id,
                        'title': game.title,
                        'room_code': game.room_code,
                        'participant_count': game.get_participant_count(),
                        'ended_at': game.ended_at.isoformat() if game.ended_at else None,
                    }
                    for game in recent_games
                ],
                'top_scores': [
                    {
                        'participant_name': participant.name,
                        'quiz_room_code': participant.quiz.room_code,
                        'total_score': participant.total_score,
                        'average_accuracy': participant.get_average_accuracy(),
                    }
                    for participant in top_scores
                ],
                'average_accuracy': round(avg_accuracy, 1),
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
def api_who_questions(request):
    """Get paginated list of who is lying questions"""
    try:
        page = int(request.GET.get('page', 1))
        per_page = 20
        
        questions = WhoQuestion.objects.filter(created_by=request.user).order_by('-created_at')
        
        # Paginate
        start = (page - 1) * per_page
        end = start + per_page
        paginated_questions = questions[start:end]
        
        return JsonResponse({
            'success': True,
            'questions': [
                {
                    'id': q.id,
                    'statement': q.statement,
                    'points': q.points,
                    'time_limit': q.time_limit,
                    'people_count': len(q.people),
                    'liars_count': len(q.get_liars()),
                    'truth_tellers_count': len(q.get_truth_tellers()),
                    'created_at': q.created_at.isoformat(),
                    'used_count': WhoAnswer.objects.filter(question=q).count(),
                }
                for q in paginated_questions
            ],
            'total_count': questions.count(),
            'has_next': end < questions.count(),
            'page': page,
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# Add these imports to the top of admin_dashboard/views.py
from who_is_that.models import WhoThatQuiz, WhoThatQuestion, WhoThatParticipant, WhoThatAnswer, WhoThatSession

# Add these view functions to admin_dashboard/views.py

@admin_required
def who_that_management(request):
    """Who is that game management page"""
    # Get recent questions
    questions = WhoThatQuestion.objects.filter(created_by=request.user).order_by('-created_at')[:20]
    
    # Get recent quizzes
    quizzes = WhoThatQuiz.objects.all().order_by('-created_at')[:20]  # Latest 20 quizzes
    
    # Get game statistics
    total_questions = WhoThatQuestion.objects.filter(is_active=True).count()
    user_questions = WhoThatQuestion.objects.filter(created_by=request.user, is_active=True).count()
    
    # Get recent game sessions
    recent_games = WhoThatQuiz.objects.filter(status='completed').order_by('-ended_at')[:10]
    
    # Get difficulty breakdown with default values
    difficulty_stats = WhoThatQuestion.objects.filter(is_active=True).values('difficulty').annotate(
        count=Count('id')
    )
    
    # Initialize with default values to avoid KeyError
    difficulty_counts = {
        'easy': 0,
        'medium': 0,
        'hard': 0
    }
    
    # Update with actual counts
    for stat in difficulty_stats:
        if stat['difficulty'] in difficulty_counts:
            difficulty_counts[stat['difficulty']] = stat['count']
    
    # Get player statistics
    total_games = WhoThatQuiz.objects.filter(status='completed').count()
    total_players = WhoThatParticipant.objects.values('name').distinct().count()
    
    # Get average accuracy
    all_answers = WhoThatAnswer.objects.all()
    if all_answers.exists():
        total_accuracy = sum(answer.get_accuracy_percentage() for answer in all_answers)
        avg_accuracy = total_accuracy / all_answers.count()
    else:
        avg_accuracy = 0

    context = {
        'questions': questions,
        'quizzes': quizzes,
        'total_questions': total_questions,
        'user_questions': user_questions,
        'recent_games': recent_games,
        'difficulty_counts': difficulty_counts,
        'total_games': total_games,
        'total_players': total_players,
        'average_accuracy': round(avg_accuracy, 1),
    }

    return render(request, 'admin_dashboard/who_that_management.html', context)


@admin_required
@require_POST
def create_who_that_quiz(request):
    """Create a new who is that quiz via AJAX"""
    try:
        quiz = WhoThatQuiz.objects.create(
            title="Who is That?",
            creator=request.user,
            status='waiting'
        )
        
        # Create associated quiz session
        WhoThatSession.objects.create(quiz=quiz)
        
        return JsonResponse({
            'success': True,
            'room_code': quiz.room_code,
            'quiz_id': quiz.id
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def who_that_monitor(request, room_code):
    """Real-time who is that quiz monitoring page"""
    quiz = get_object_or_404(WhoThatQuiz, room_code=room_code)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:who_that_management')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    available_questions = WhoThatQuestion.objects.filter(created_by=request.user, is_active=True).order_by('-created_at')
    
    # Get or create quiz session
    quiz_session, created = WhoThatSession.objects.get_or_create(quiz=quiz)
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'available_questions': available_questions,
        'quiz_session': quiz_session,
    }
    return render(request, 'admin_dashboard/who_that_monitor.html', context)


@admin_required
@require_POST
def add_who_that_question(request):
    """Add a new who is that question via AJAX"""
    try:
        question_text = request.POST.get('question_text', 'Who is this person?').strip()
        correct_answer = request.POST.get('correct_answer', '').strip()
        alternative_answers = request.POST.get('alternative_answers', '').strip()
        difficulty = request.POST.get('difficulty', 'medium')
        points = int(request.POST.get('points', 100))
        time_limit = int(request.POST.get('time_limit', 30))
        hint_text = request.POST.get('hint_text', '').strip()
        explanation = request.POST.get('explanation', '').strip()
        category = request.POST.get('category', '').strip()
        
        # Handle image upload
        image = request.FILES.get('image')
        
        # Validate required fields
        if not correct_answer:
            return JsonResponse({
                'success': False,
                'error': 'Correct answer is required.'
            }, status=400)
        
        if not image:
            return JsonResponse({
                'success': False,
                'error': 'Image is required.'
            }, status=400)
        
        # Validate difficulty
        if difficulty not in ['easy', 'medium', 'hard']:
            return JsonResponse({
                'success': False,
                'error': 'Invalid difficulty level.'
            }, status=400)
        
        # Process alternative answers
        alt_answers_list = []
        if alternative_answers:
            # Split by comma or newline and clean up
            for answer in alternative_answers.replace('\n', ',').split(','):
                answer = answer.strip()
                if answer and answer not in alt_answers_list:
                    alt_answers_list.append(answer)
        
        # Create question
        question = WhoThatQuestion.objects.create(
            question_text=question_text,
            image=image,
            correct_answer=correct_answer,
            alternative_answers=alt_answers_list,
            difficulty=difficulty,
            points=points,
            time_limit=time_limit,
            hint_text=hint_text if hint_text else None,
            explanation=explanation if explanation else None,
            category=category if category else None,
            created_by=request.user
        )
        
        return JsonResponse({
            'success': True,
            'question_id': question.id,
            'message': 'Question added successfully!'
        })
        
    except ValueError as e:
        return JsonResponse({
            'success': False,
            'error': 'Invalid numeric values provided.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
@require_POST
def delete_who_that_question(request):
    """Delete a who is that question via AJAX"""
    try:
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(WhoThatQuestion, id=question_id, created_by=request.user)
        
        # Check if question has been used in games
        if WhoThatAnswer.objects.filter(question=question).exists():
            # Soft delete - just deactivate
            question.is_active = False
            question.save()
            message = 'Question deactivated (it has been used in games).'
        else:
            # Hard delete
            question.delete()
            message = 'Question deleted successfully.'
        
        return JsonResponse({
            'success': True,
            'message': message
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
@require_POST
def start_who_that_quiz(request, room_code):
    """Start a who is that quiz"""
    try:
        quiz = get_object_or_404(WhoThatQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to start this quiz.'
            }, status=403)
        
        quiz.start_quiz()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_who_that_quiz(request):
    """End a who is that quiz via AJAX"""
    try:
        data = json.loads(request.body)
        quiz_id = data.get('quiz_id')
        
        quiz = get_object_or_404(WhoThatQuiz, id=quiz_id)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_who_that_quiz_by_room_code(request, room_code):
    """End a who is that quiz by room code"""
    try:
        quiz = get_object_or_404(WhoThatQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def send_who_that_question(request, room_code):
    """Send a question to who is that quiz participants"""
    try:
        quiz = get_object_or_404(WhoThatQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to send questions to this quiz.'
            }, status=403)
        
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(WhoThatQuestion, id=question_id, created_by=request.user, is_active=True)
        
        # Get or create quiz session
        quiz_session, created = WhoThatSession.objects.get_or_create(quiz=quiz)
        
        # Send the question
        quiz_session.send_question(question)
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_who_that_question(request, room_code):
    """End the current who is that question"""
    try:
        quiz = get_object_or_404(WhoThatQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to control this quiz.'
            }, status=403)
        
        # Get quiz session
        quiz_session = get_object_or_404(WhoThatSession, quiz=quiz)
        
        # End current question
        quiz_session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def who_that_game_details(request, quiz_id):
    """View detailed results of a specific who is that quiz"""
    quiz = get_object_or_404(WhoThatQuiz, id=quiz_id)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:who_that_management')
    
    participants = quiz.participants.all().order_by('-total_score', 'name')
    answers = WhoThatAnswer.objects.filter(quiz=quiz).select_related('question', 'participant').order_by('submitted_at')
    
    # Calculate quiz statistics
    quiz_stats = {
        'total_participants': participants.count(),
        'total_questions': quiz.session.total_questions_sent if hasattr(quiz, 'session') else 0,
        'total_answers': answers.count(),
        'average_score': 0,
        'average_accuracy': 0,
        'correct_answers': 0,
    }
    
    if participants.exists():
        total_scores = [p.total_score for p in participants]
        quiz_stats['average_score'] = sum(total_scores) / len(total_scores)
    
    if answers.exists():
        total_accuracy = sum(answer.get_accuracy_percentage() for answer in answers)
        quiz_stats['average_accuracy'] = total_accuracy / answers.count()
        quiz_stats['correct_answers'] = answers.filter(is_correct=True).count()
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'answers': answers,
        'quiz_stats': quiz_stats,
    }
    
    return render(request, 'admin_dashboard/who_that_game_details.html', context)


# API endpoints for real-time data
@admin_required
def api_who_that_quiz_stats(request, room_code):
    """Get real-time who is that quiz statistics"""
    try:
        quiz = get_object_or_404(WhoThatQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all()
        
        stats = {
            'participant_count': participants.count(),
            'active_participants': participants.filter(is_active=True).count(),
            'total_answers': WhoThatAnswer.objects.filter(quiz=quiz).count(),
            'current_question_responses': 0,
            'average_score': 0,
            'average_accuracy': 0,
            'correct_answers': 0,
        }
        
        if participants.exists():
            total_scores = [p.total_score for p in participants]
            stats['average_score'] = sum(total_scores) / len(total_scores)
            
        # Get all answers for this quiz to calculate accuracy
        all_answers = WhoThatAnswer.objects.filter(quiz=quiz)
        if all_answers.exists():
            total_accuracy = sum(answer.get_accuracy_percentage() for answer in all_answers)
            stats['average_accuracy'] = total_accuracy / all_answers.count()
            stats['correct_answers'] = all_answers.filter(is_correct=True).count()
        
        # Current question stats
        if quiz.current_question:
            current_answers = WhoThatAnswer.objects.filter(
                quiz=quiz, 
                question=quiz.current_question
            )
            stats['current_question_responses'] = current_answers.count()
            if current_answers.exists():
                current_accuracy = sum(answer.get_accuracy_percentage() for answer in current_answers)
                stats['current_question_avg_accuracy'] = current_accuracy / current_answers.count()
                stats['current_question_correct'] = current_answers.filter(is_correct=True).count()
        
        return JsonResponse({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_who_that_participants(request, room_code):
    """Get current who is that participants list"""
    try:
        quiz = get_object_or_404(WhoThatQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all().order_by('-total_score', 'name')
        
        participants_data = []
        for participant in participants:
            participants_data.append({
                'id': participant.id,
                'name': participant.name,
                'total_score': participant.total_score,
                'questions_answered': participant.questions_answered,
                'correct_answers': participant.correct_answers,
                'is_active': participant.is_active,
                'rank': participant.get_rank(),
                'average_accuracy': participant.get_average_accuracy(),
                'accuracy_percentage': participant.get_accuracy_percentage(),
                'joined_at': participant.joined_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'participants': participants_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_who_that_live_responses(request, room_code):
    """Get live responses for current who is that question"""
    try:
        quiz = get_object_or_404(WhoThatQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        if not quiz.current_question:
            return JsonResponse({
                'success': True,
                'responses': []
            })
        
        responses = WhoThatAnswer.objects.filter(
            quiz=quiz,
            question=quiz.current_question
        ).select_related('participant').order_by('-submitted_at')[:20]
        
        responses_data = []
        for response in responses:
            responses_data.append({
                'participant_name': response.participant.name,
                'user_answer': response.user_answer,
                'points_earned': response.points_earned,
                'is_correct': response.is_correct,
                'accuracy_percentage': response.get_accuracy_percentage(),
                'match_quality': response.get_match_quality(),
                'time_taken': response.time_taken,
                'submitted_at': response.submitted_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'responses': responses_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_who_that_stats(request):
    """Get who is that game statistics for dashboard"""
    try:
        # Basic stats
        total_questions = WhoThatQuestion.objects.filter(is_active=True).count()
        total_games = WhoThatQuiz.objects.filter(status='completed').count()
        total_players = WhoThatParticipant.objects.values('name').distinct().count()
        
        # Recent activity
        recent_games = WhoThatQuiz.objects.filter(status='completed').order_by('-ended_at')[:5]
        
        # Top scores
        top_scores = WhoThatParticipant.objects.filter(quiz__status='completed').order_by('-total_score')[:5]
        
        # Average stats
        all_answers = WhoThatAnswer.objects.all()
        avg_accuracy = 0
        if all_answers.exists():
            total_accuracy = sum(answer.get_accuracy_percentage() for answer in all_answers)
            avg_accuracy = total_accuracy / all_answers.count()
        
        return JsonResponse({
            'success': True,
            'stats': {
                'total_questions': total_questions,
                'total_games': total_games,
                'total_players': total_players,
                'recent_games': [
                    {
                        'id': game.id,
                        'title': game.title,
                        'room_code': game.room_code,
                        'participant_count': game.get_participant_count(),
                        'ended_at': game.ended_at.isoformat() if game.ended_at else None,
                    }
                    for game in recent_games
                ],
                'top_scores': [
                    {
                        'participant_name': participant.name,
                        'quiz_room_code': participant.quiz.room_code,
                        'total_score': participant.total_score,
                        'accuracy_percentage': participant.get_accuracy_percentage(),
                    }
                    for participant in top_scores
                ],
                'average_accuracy': round(avg_accuracy, 1),
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
def api_who_that_questions(request):
    """Get paginated list of who is that questions"""
    try:
        difficulty = request.GET.get('difficulty', 'all')
        page = int(request.GET.get('page', 1))
        per_page = 20
        
        questions = WhoThatQuestion.objects.filter(created_by=request.user)
        
        if difficulty != 'all':
            questions = questions.filter(difficulty=difficulty)
        
        questions = questions.order_by('-created_at')
        
        # Paginate
        start = (page - 1) * per_page
        end = start + per_page
        paginated_questions = questions[start:end]
        
        return JsonResponse({
            'success': True,
            'questions': [
                {
                    'id': q.id,
                    'question_text': q.question_text,
                    'correct_answer': q.correct_answer,
                    'alternative_answers': q.alternative_answers,
                    'difficulty': q.difficulty,
                    'category': q.category or 'General',
                    'points': q.points,
                    'time_limit': q.time_limit,
                    'has_image': bool(q.image),
                    'is_active': q.is_active,
                    'created_at': q.created_at.isoformat(),
                    'used_count': WhoThatAnswer.objects.filter(question=q).count(),
                }
                for q in paginated_questions
            ],
            'total_count': questions.count(),
            'has_next': end < questions.count(),
            'page': page,
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
    

# Add these imports to the top of admin_dashboard/views.py
from black_jack_quiz.models import BlackJackQuiz, BlackJackQuestion, BlackJackParticipant, BlackJackAnswer, BlackJackSession

# Add these view functions to admin_dashboard/views.py

@admin_required
def blackjack_management(request):
    """BlackJack quiz management page"""
    # Get recent questions
    questions = BlackJackQuestion.objects.filter(created_by=request.user).order_by('-created_at')[:20]
    
    # Get recent quizzes
    quizzes = BlackJackQuiz.objects.all().order_by('-created_at')[:20]
    
    # Get game statistics
    total_questions = BlackJackQuestion.objects.filter(is_active=True).count()
    user_questions = BlackJackQuestion.objects.filter(created_by=request.user, is_active=True).count()
    
    # Get recent game sessions
    recent_games = BlackJackQuiz.objects.filter(status='completed').order_by('-ended_at')[:10]
    
    # Get difficulty breakdown with default values
    difficulty_stats = BlackJackQuestion.objects.filter(is_active=True).values('difficulty').annotate(
        count=Count('id')
    )
    
    # Initialize with default values to avoid KeyError
    difficulty_counts = {
        'easy': 0,
        'medium': 0,
        'hard': 0
    }
    
    # Update with actual counts
    for stat in difficulty_stats:
        if stat['difficulty'] in difficulty_counts:
            difficulty_counts[stat['difficulty']] = stat['count']
    
    # Get player statistics
    total_games = BlackJackQuiz.objects.filter(status='completed').count()
    total_players = BlackJackParticipant.objects.values('name').distinct().count()
    
    # Calculate bust rate
    total_participants = BlackJackParticipant.objects.count()
    busted_participants = BlackJackParticipant.objects.filter(is_busted=True).count()
    bust_rate = (busted_participants / total_participants * 100) if total_participants > 0 else 0

    context = {
        'questions': questions,
        'quizzes': quizzes,
        'total_questions': total_questions,
        'user_questions': user_questions,
        'recent_games': recent_games,
        'difficulty_counts': difficulty_counts,
        'total_games': total_games,
        'total_players': total_players,
        'bust_rate': round(bust_rate, 1),
    }

    return render(request, 'admin_dashboard/blackjack_management.html', context)


@admin_required
@require_POST
def create_blackjack_quiz(request):
    """Create a new BlackJack quiz via AJAX"""
    try:
        quiz = BlackJackQuiz.objects.create(
            title="BlackJack Quiz",
            creator=request.user,
            status='waiting'
        )
        
        # Create associated quiz session
        BlackJackSession.objects.create(quiz=quiz)
        
        return JsonResponse({
            'success': True,
            'room_code': quiz.room_code,
            'quiz_id': quiz.id
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def blackjack_monitor(request, room_code):
    """Real-time BlackJack quiz monitoring page"""
    quiz = get_object_or_404(BlackJackQuiz, room_code=room_code)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:blackjack_management')
    
    participants = quiz.participants.all().order_by('final_score', 'name')  # Lower score is better
    available_questions = BlackJackQuestion.objects.filter(created_by=request.user, is_active=True).order_by('-created_at')
    
    # Get or create quiz session
    quiz_session, created = BlackJackSession.objects.get_or_create(quiz=quiz)
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'available_questions': available_questions,
        'quiz_session': quiz_session,
    }
    return render(request, 'admin_dashboard/blackjack_monitor.html', context)


@admin_required
@require_POST
def add_blackjack_question(request):
    """Add a new BlackJack question via AJAX"""
    try:
        data = json.loads(request.body)
        
        question_text = data.get('question_text', '').strip()
        correct_answer = int(data.get('correct_answer'))
        difficulty = data.get('difficulty', 'medium')
        time_limit = int(data.get('time_limit', 30))
        hint_text = data.get('hint_text', '').strip()
        explanation = data.get('explanation', '').strip()
        
        # Validate required fields
        if not question_text:
            return JsonResponse({
                'success': False,
                'error': 'Question text is required.'
            }, status=400)
        
        # Validate difficulty
        if difficulty not in ['easy', 'medium', 'hard']:
            return JsonResponse({
                'success': False,
                'error': 'Invalid difficulty level.'
            }, status=400)
        
        # Validate time limit
        if not (10 <= time_limit <= 120):
            return JsonResponse({
                'success': False,
                'error': 'Time limit must be between 10 and 120 seconds.'
            }, status=400)
        
        # Create question
        question = BlackJackQuestion.objects.create(
            question_text=question_text,
            correct_answer=correct_answer,
            difficulty=difficulty,
            time_limit=time_limit,
            hint_text=hint_text if hint_text else None,
            explanation=explanation if explanation else None,
            created_by=request.user
        )
        
        return JsonResponse({
            'success': True,
            'question_id': question.id,
            'message': 'Question added successfully!'
        })
        
    except ValueError as e:
        return JsonResponse({
            'success': False,
            'error': 'Invalid numeric values provided.'
        }, status=400)
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
@require_POST
def delete_blackjack_question(request):
    """Delete a BlackJack question via AJAX"""
    try:
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(BlackJackQuestion, id=question_id, created_by=request.user)
        
        # Check if question has been used in games
        if BlackJackAnswer.objects.filter(question=question).exists():
            # Soft delete - just deactivate
            question.is_active = False
            question.save()
            message = 'Question deactivated (it has been used in games).'
        else:
            # Hard delete
            question.delete()
            message = 'Question deleted successfully.'
        
        return JsonResponse({
            'success': True,
            'message': message
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data.'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
@require_POST
def start_blackjack_quiz(request, room_code):
    """Start a BlackJack quiz"""
    try:
        quiz = get_object_or_404(BlackJackQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to start this quiz.'
            }, status=403)
        
        quiz.start_quiz()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_blackjack_quiz(request):
    """End a BlackJack quiz via AJAX"""
    try:
        data = json.loads(request.body)
        quiz_id = data.get('quiz_id')
        
        quiz = get_object_or_404(BlackJackQuiz, id=quiz_id)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_blackjack_quiz_by_room_code(request, room_code):
    """End a BlackJack quiz by room code"""
    try:
        quiz = get_object_or_404(BlackJackQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to end this quiz.'
            }, status=403)
        
        quiz.end_quiz('completed')
        
        # End current question if active
        if hasattr(quiz, 'session'):
            quiz.session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def send_blackjack_question(request, room_code):
    """Send a question to BlackJack quiz participants"""
    try:
        quiz = get_object_or_404(BlackJackQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to send questions to this quiz.'
            }, status=403)
        
        data = json.loads(request.body)
        question_id = data.get('question_id')
        
        question = get_object_or_404(BlackJackQuestion, id=question_id, created_by=request.user, is_active=True)
        
        # Get or create quiz session
        quiz_session, created = BlackJackSession.objects.get_or_create(quiz=quiz)
        
        # Send the question
        quiz_session.send_question(question)
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
@require_POST
def end_blackjack_question(request, room_code):
    """End the current BlackJack question"""
    try:
        quiz = get_object_or_404(BlackJackQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({
                'success': False,
                'error': 'You are not authorized to control this quiz.'
            }, status=403)
        
        # Get quiz session
        quiz_session = get_object_or_404(BlackJackSession, quiz=quiz)
        
        # End current question
        quiz_session.end_current_question()
        
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def blackjack_game_details(request, quiz_id):
    """View detailed results of a specific BlackJack quiz"""
    quiz = get_object_or_404(BlackJackQuiz, id=quiz_id)
    
    # Ensure the logged-in user is the creator or is admin
    if not request.user.is_superuser and quiz.creator != request.user:
        return redirect('admin_dashboard:blackjack_management')
    
    # Order participants by final_score (lower is better), then by name
    participants = quiz.participants.all().order_by('final_score', 'name')
    answers = BlackJackAnswer.objects.filter(quiz=quiz).select_related('question', 'participant').order_by('question_number', 'submitted_at')
    
    # Calculate quiz statistics
    quiz_stats = {
        'total_participants': participants.count(),
        'total_questions': quiz.session.total_questions_sent if hasattr(quiz, 'session') else 0,
        'total_answers': answers.count(),
        'average_points': 0,
        'busted_participants': participants.filter(is_busted=True).count(),
        'blackjack_participants': participants.filter(total_points=21).count(),
        'perfect_scores': answers.filter(points_earned=0).count(),
    }
    
    if participants.exists():
        total_points = [p.total_points for p in participants]
        quiz_stats['average_points'] = sum(total_points) / len(total_points)
    
    context = {
        'quiz': quiz,
        'participants': participants,
        'answers': answers,
        'quiz_stats': quiz_stats,
    }
    
    return render(request, 'admin_dashboard/blackjack_game_details.html', context)


# API endpoints for real-time data
@admin_required
def api_blackjack_quiz_stats(request, room_code):
    """Get real-time BlackJack quiz statistics"""
    try:
        quiz = get_object_or_404(BlackJackQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all()
        
        stats = {
            'participant_count': participants.count(),
            'active_participants': participants.filter(is_active=True).count(),
            'total_answers': BlackJackAnswer.objects.filter(quiz=quiz).count(),
            'current_question_responses': 0,
            'average_points': 0,
            'busted_count': participants.filter(is_busted=True).count(),
            'blackjack_count': participants.filter(total_points=21).count(),
            'current_question_number': quiz.current_question_number,
        }
        
        if participants.exists():
            total_points = [p.total_points for p in participants]
            stats['average_points'] = sum(total_points) / len(total_points)
        
        # Current question stats
        if quiz.current_question:
            current_answers = BlackJackAnswer.objects.filter(
                quiz=quiz, 
                question=quiz.current_question
            )
            stats['current_question_responses'] = current_answers.count()
            if current_answers.exists():
                avg_points = sum(answer.points_earned for answer in current_answers) / current_answers.count()
                stats['current_question_avg_points'] = avg_points
        
        return JsonResponse({
            'success': True,
            'stats': stats
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_blackjack_participants(request, room_code):
    """Get current BlackJack participants list"""
    try:
        quiz = get_object_or_404(BlackJackQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        participants = quiz.participants.all().order_by('final_score', 'name')
        
        participants_data = []
        for participant in participants:
            participants_data.append({
                'id': participant.id,
                'name': participant.name,
                'total_points': participant.total_points,
                'questions_answered': participant.questions_answered,
                'is_active': participant.is_active,
                'is_busted': participant.is_busted,
                'rank': participant.get_rank(),
                'status': participant.get_status(),
                'distance_from_21': participant.get_distance_from_21(),
                'joined_at': participant.joined_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'participants': participants_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_blackjack_live_responses(request, room_code):
    """Get live responses for current BlackJack question"""
    try:
        quiz = get_object_or_404(BlackJackQuiz, room_code=room_code)
        
        # Ensure the logged-in user is the creator or is admin
        if not request.user.is_superuser and quiz.creator != request.user:
            return JsonResponse({'error': 'Unauthorized'}, status=403)
        
        if not quiz.current_question:
            return JsonResponse({
                'success': True,
                'responses': []
            })
        
        responses = BlackJackAnswer.objects.filter(
            quiz=quiz,
            question=quiz.current_question
        ).select_related('participant').order_by('-submitted_at')[:20]
        
        responses_data = []
        for response in responses:
            responses_data.append({
                'participant_name': response.participant.name,
                'user_answer': response.user_answer,
                'points_earned': response.points_earned,
                'difference': response.get_difference(),
                'difference_direction': response.get_difference_direction(),
                'total_points': response.participant.total_points,
                'is_busted': response.participant.is_busted,
                'status': response.participant.get_status(),
                'time_taken': response.time_taken,
                'question_number': response.question_number,
                'submitted_at': response.submitted_at.isoformat(),
            })
        
        return JsonResponse({
            'success': True,
            'responses': responses_data
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@admin_required
def api_blackjack_stats(request):
    """Get BlackJack game statistics for dashboard"""
    try:
        # Basic stats
        total_questions = BlackJackQuestion.objects.filter(is_active=True).count()
        total_games = BlackJackQuiz.objects.filter(status='completed').count()
        total_players = BlackJackParticipant.objects.values('name').distinct().count()
        
        # Recent activity
        recent_games = BlackJackQuiz.objects.filter(status='completed').order_by('-ended_at')[:5]
        
        # Top scores (non-busted players closest to 21)
        top_scores = BlackJackParticipant.objects.filter(
            quiz__status='completed',
            is_busted=False
        ).order_by('final_score')[:5]
        
        # Calculate bust rate
        total_participants = BlackJackParticipant.objects.count()
        busted_participants = BlackJackParticipant.objects.filter(is_busted=True).count()
        bust_rate = (busted_participants / total_participants * 100) if total_participants > 0 else 0
        
        return JsonResponse({
            'success': True,
            'stats': {
                'total_questions': total_questions,
                'total_games': total_games,
                'total_players': total_players,
                'recent_games': [
                    {
                        'id': game.id,
                        'title': game.title,
                        'room_code': game.room_code,
                        'participant_count': game.get_participant_count(),
                        'ended_at': game.ended_at.isoformat() if game.ended_at else None,
                    }
                    for game in recent_games
                ],
                'top_scores': [
                    {
                        'participant_name': participant.name,
                        'quiz_room_code': participant.quiz.room_code,
                        'total_points': participant.total_points,
                        'distance_from_21': participant.get_distance_from_21(),
                        'status': participant.get_status(),
                    }
                    for participant in top_scores
                ],
                'bust_rate': round(bust_rate, 1),
                'blackjack_rate': round(
                    (BlackJackParticipant.objects.filter(total_points=21).count() / 
                     total_participants * 100) if total_participants > 0 else 0, 1
                ),
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@admin_required
def api_blackjack_questions(request):
    """Get paginated list of BlackJack questions"""
    try:
        difficulty = request.GET.get('difficulty', 'all')
        page = int(request.GET.get('page', 1))
        per_page = 20
        
        questions = BlackJackQuestion.objects.filter(created_by=request.user)
        
        if difficulty != 'all':
            questions = questions.filter(difficulty=difficulty)
        
        questions = questions.order_by('-created_at')
        
        # Paginate
        start = (page - 1) * per_page
        end = start + per_page
        paginated_questions = questions[start:end]
        
        return JsonResponse({
            'success': True,
            'questions': [
                {
                    'id': q.id,
                    'question_text': q.question_text,
                    'correct_answer': q.correct_answer,
                    'difficulty': q.difficulty,
                    'time_limit': q.time_limit,
                    'is_active': q.is_active,
                    'created_at': q.created_at.isoformat(),
                    'used_count': BlackJackAnswer.objects.filter(question=q).count(),
                }
                for q in paginated_questions
            ],
            'total_count': questions.count(),
            'has_next': end < questions.count(),
            'page': page,
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)