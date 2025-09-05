import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone
from .models import BlackJackQuiz, BlackJackParticipant, BlackJackQuestion, BlackJackAnswer


class BlackJackConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_code = self.scope['url_route']['kwargs']['room_code']
        self.room_group_name = f'blackjack_{self.room_code}'

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()

        # Send connection confirmation
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'message': 'Connected to BlackJack quiz session'
        }))

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    # Receive message from WebSocket
    async def receive(self, text_data):
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type')
            
            if message_type == 'admin_start_quiz':
                await self.handle_admin_start_quiz(text_data_json)
            elif message_type == 'admin_send_question':
                await self.handle_admin_send_question(text_data_json)
            elif message_type == 'admin_end_question':
                await self.handle_admin_end_question(text_data_json)
            elif message_type == 'admin_end_quiz':
                await self.handle_admin_end_quiz(text_data_json)
            elif message_type == 'participant_submit_answer':
                await self.handle_participant_submit_answer(text_data_json)
            elif message_type == 'participant_join':
                await self.handle_participant_join(text_data_json)
            elif message_type == 'ping':
                await self.handle_ping()
                
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON'
            }))

    async def handle_admin_start_quiz(self, data):
        """Handle admin starting the quiz"""
        quiz = await self.get_quiz()
        if quiz:
            print(quiz.get('id'))
            await self.start_quiz_db(quiz.get('id'))
            
            # Broadcast to all participants
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'quiz_started',
                    'message': 'BlackJack Quiz has started!'
                }
            )

    async def handle_admin_send_question(self, data):
        """Handle admin sending a new question"""
        question_id = data.get('question_id')
        quiz = await self.get_quiz()
        
        if not quiz:
            return
            
        question = await self.get_question(question_id)
        if not question:
            return

        # Update quiz with new question
        await self.update_quiz_question(quiz, question)
        
        # Get question data
        question_data = await self.get_question_data(question)
        
        # Broadcast new question to all participants
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'question_started',
                'question': {
                    'id': question.id,
                    'question_text': question.question_text,
                    'time_limit': question.time_limit,
                    'hint_text': question.hint_text,
                    'question_number': quiz['current_question_number']
                }
            }
        )

    async def handle_admin_end_question(self, data):
        """Handle admin ending current question"""
        quiz = await self.get_quiz()
        if quiz:
            # Get the correct answer before clearing the question
            correct_answer_data = await self.get_current_question_answer(quiz)
            
            await self.clear_current_question(quiz.get('id'))
            
            # Check if quiz is complete (5 questions asked)
            quiz_complete = quiz['current_question_number'] >= 5
            
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'question_ended',
                    'message': 'Time\'s up!',
                    'correct_answer': correct_answer_data,
                    'quiz_complete': quiz_complete
                }
            )

    async def handle_admin_end_quiz(self, data):
        """Handle admin ending the quiz"""
        quiz = await self.get_quiz()
        if quiz:
            await self.end_quiz_db(quiz.get('id'))
            
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'quiz_ended',
                    'message': 'BlackJack Quiz has ended. Thank you for playing!'
                }
            )

    async def handle_participant_submit_answer(self, data):
        """Handle participant submitting their answer"""
        participant_name = data.get('participant_name')
        user_answer = data.get('user_answer')
        time_taken = data.get('time_taken', 0)

        # Save the answer
        answer_result = await self.save_participant_answer(
            participant_name, user_answer, time_taken
        )
        
        if answer_result:
            # Send confirmation to participant
            await self.send(text_data=json.dumps({
                'type': 'answer_submitted',
                'message': 'Answer submitted successfully',
                'points_earned': answer_result['points_earned'],
                'user_answer': answer_result['user_answer'],
                'difference': answer_result['difference'],
                'total_points': answer_result['total_points'],
                'is_busted': answer_result['is_busted'],
                'questions_remaining': max(0, 5 - answer_result['questions_answered'])
            }))

            # Broadcast to admin dashboard (live answers)
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'participant_answered',
                    'answer': {
                        'participant_name': participant_name,
                        'user_answer': answer_result['user_answer'],
                        'points_earned': answer_result['points_earned'],
                        'difference': answer_result['difference'],
                        'total_points': answer_result['total_points'],
                        'is_busted': answer_result['is_busted'],
                        'status': answer_result['status'],
                        'time_taken': time_taken,
                        'question_number': answer_result['question_number']
                    }
                }
            )

    async def handle_participant_join(self, data):
        """Handle new participant joining"""
        participant_name = data.get('participant_name')
        participant = await self.get_participant_by_name(participant_name)
        
        if participant:
            await self.mark_participant_active(participant['id'])
            
            # Broadcast to admin
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'participant_joined',
                    'participant': {
                        'name': participant['name'],
                        'total_points': participant['total_points'],
                        'is_busted': participant['is_busted'],
                        'status': participant['status']
                    }
                }
            )

    async def handle_ping(self):
        """Handle ping for keeping connection alive"""
        await self.send(text_data=json.dumps({
            'type': 'pong'
        }))

    # Event handlers for group messages
    async def quiz_started(self, event):
        """Send quiz started message"""
        await self.send(text_data=json.dumps({
            'type': 'quiz_started',
            'message': event['message']
        }))

    async def question_started(self, event):
        """Send new question to client"""
        await self.send(text_data=json.dumps({
            'type': 'question_started',
            'question': event['question']
        }))

    async def question_ended(self, event):
        """Send question ended message"""
        await self.send(text_data=json.dumps({
            'type': 'question_ended',
            'message': event['message'],
            'correct_answer': event.get('correct_answer'),
            'quiz_complete': event.get('quiz_complete', False)
        }))

    async def quiz_ended(self, event):
        """Send quiz ended message"""
        await self.send(text_data=json.dumps({
            'type': 'quiz_ended',
            'message': event['message']
        }))

    async def participant_answered(self, event):
        """Send participant answer to admin"""
        await self.send(text_data=json.dumps({
            'type': 'participant_answered',
            'answer': event['answer']
        }))

    async def participant_joined(self, event):
        """Send new participant info to admin"""
        await self.send(text_data=json.dumps({
            'type': 'participant_joined',
            'participant': event['participant']
        }))

    # Database operations
    @database_sync_to_async
    def get_quiz(self):
        try:
            quiz = BlackJackQuiz.objects.get(room_code=self.room_code)
            return {
                'id': quiz.id,
                'room_code': quiz.room_code,
                'status': quiz.status,
                'current_question_number': quiz.current_question_number,
                'total_questions': quiz.total_questions
            }
        except BlackJackQuiz.DoesNotExist:
            return None

    @database_sync_to_async
    def get_question(self, question_id):
        try:
            return BlackJackQuestion.objects.get(id=question_id)
        except BlackJackQuestion.DoesNotExist:
            return None

    @database_sync_to_async
    def get_participant_by_name(self, participant_name):
        try:
            quiz = BlackJackQuiz.objects.get(room_code=self.room_code)
            participant = quiz.participants.get(name=participant_name)
            return {
                'id': participant.id,
                'name': participant.name,
                'total_points': participant.total_points,
                'is_busted': participant.is_busted,
                'status': participant.get_status()
            }
        except (BlackJackQuiz.DoesNotExist, BlackJackParticipant.DoesNotExist):
            return None

    @database_sync_to_async
    def start_quiz_db(self, quiz_id):
        try:
            quiz = BlackJackQuiz.objects.get(id=quiz_id)
            quiz.status = 'active'
            quiz.started_at = timezone.now()
            quiz.save()
        except BlackJackQuiz.DoesNotExist:
            pass

    @database_sync_to_async
    def end_quiz_db(self, quiz_id):
        try:
            quiz = BlackJackQuiz.objects.get(id=quiz_id)
            quiz.status = 'completed'
            quiz.ended_at = timezone.now()
            quiz.current_question = None
            quiz.save()
        except BlackJackQuiz.DoesNotExist:
            pass

    @database_sync_to_async
    def update_quiz_question(self, quiz_data, question):
        try:
            quiz = BlackJackQuiz.objects.get(id=quiz_data['id'])
            quiz.current_question = question
            quiz.question_start_time = timezone.now()
            quiz.current_question_number += 1
            quiz.save()
            
            # Update session
            if hasattr(quiz, 'session'):
                quiz.session.send_question(question)
        except BlackJackQuiz.DoesNotExist:
            pass

    @database_sync_to_async
    def clear_current_question(self, quiz_id):
        try:
            quiz = BlackJackQuiz.objects.get(id=quiz_id)
            quiz.current_question = None
            quiz.question_start_time = None
            quiz.save()
            
            # End current question in session
            if hasattr(quiz, 'session'):
                quiz.session.end_current_question()
        except BlackJackQuiz.DoesNotExist:
            pass

    @database_sync_to_async
    def get_current_question_answer(self, quiz_data):
        """Get the correct answer for the current question"""
        try:
            quiz = BlackJackQuiz.objects.get(id=quiz_data['id'])
            if quiz.current_question:
                return {
                    'correct_answer': quiz.current_question.correct_answer,
                    'explanation': quiz.current_question.explanation
                }
        except BlackJackQuiz.DoesNotExist:
            pass
        return None

    @database_sync_to_async
    def get_question_data(self, question):
        return {
            'time_limit': question.time_limit,
            'difficulty': question.difficulty
        }

    @database_sync_to_async
    def save_participant_answer(self, participant_name, user_answer, time_taken):
        try:
            quiz = BlackJackQuiz.objects.get(room_code=self.room_code)
            participant = quiz.participants.get(name=participant_name)
            
            if not quiz.current_question:
                return None
            
            # Check if answer already exists
            existing_answer = BlackJackAnswer.objects.filter(
                quiz=quiz,
                participant=participant,
                question=quiz.current_question
            ).first()
            
            if existing_answer:
                return None  # Already answered
            
            # Convert user answer to integer
            try:
                user_answer_int = int(user_answer)
            except (ValueError, TypeError):
                return None
            
            # Create new answer
            answer = BlackJackAnswer.objects.create(
                quiz=quiz,
                participant=participant,
                question=quiz.current_question,
                user_answer=user_answer_int,
                time_taken=time_taken,
                question_number=quiz.current_question_number
            )
            
            # Refresh participant data after score calculation
            participant.refresh_from_db()
            
            return {
                'points_earned': answer.points_earned,
                'user_answer': answer.user_answer,
                'difference': answer.get_difference(),
                'total_points': participant.total_points,
                'is_busted': participant.is_busted,
                'status': participant.get_status(),
                'questions_answered': participant.questions_answered,
                'question_number': answer.question_number
            }
            
        except (BlackJackQuiz.DoesNotExist, BlackJackParticipant.DoesNotExist):
            return None

    @database_sync_to_async
    def mark_participant_active(self, participant_id):
        try:
            participant = BlackJackParticipant.objects.get(id=participant_id)
            participant.is_active = True
            participant.last_activity = timezone.now()
            participant.save()
        except BlackJackParticipant.DoesNotExist:
            pass