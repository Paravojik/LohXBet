from django.shortcuts import render, redirect
from django.contrib import messages
from decimal import Decimal, InvalidOperation

from .models import UserProfile


def balance(request):
    if not request.user.is_authenticated:
        return redirect('login')
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        try:
            amount = Decimal(request.POST.get('amount', '0'))
        except InvalidOperation:
            amount = Decimal('0')

        if amount.is_finite() and amount > 0:
            profile.userBalance += amount
            profile.save()
            messages.success(request, 'Funds added successfully.')
        else:
            messages.error(request, 'Enter a positive amount.')
    return render(request, 'users/balance.html')
