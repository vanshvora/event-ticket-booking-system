from rest_framework.generics import CreateAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView

from .serializers import CurrentAccountSerializer, LoginSerializer, RegistrationSerializer


class RegistrationView(CreateAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = RegistrationSerializer


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer


class CurrentAccountView(RetrieveAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = CurrentAccountSerializer

    def get_object(self):
        return self.request.user
