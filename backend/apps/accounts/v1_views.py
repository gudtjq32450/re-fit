from django.contrib.auth import get_user_model
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

User = get_user_model()


class SignupV1View(APIView):
    """POST /api/v1/auth/signup/ — email, nickname, password -> 201 { id, nickname }"""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        nickname = (request.data.get("nickname") or "").strip()
        password = request.data.get("password") or ""

        if not email or not nickname or len(password) < 6:
            return Response(
                {"detail": "email, nickname, password(6자 이상)가 필요합니다."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(email=email).exists():
            return Response(
                {"code": "EMAIL_EXISTS", "detail": "이미 사용 중인 이메일입니다."},
                status=status.HTTP_409_CONFLICT,
            )
        if User.objects.filter(username=nickname).exists():
            return Response(
                {"code": "NICKNAME_EXISTS", "detail": "이미 사용 중인 닉네임입니다."},
                status=status.HTTP_409_CONFLICT,
            )

        user = User.objects.create_user(username=nickname, email=email, password=password)
        return Response({"id": user.id, "nickname": user.username}, status=status.HTTP_201_CREATED)
