using Eshara_GP.Data;
using Eshara_GP.DTOs.Auth;
using Eshara_GP.Services.Interfaces;
using Microsoft.EntityFrameworkCore;

namespace Eshara_GP.Services.Implementations
{
    public class PasswordResetService : IPasswordResetService
    {
        private readonly AppDbContext _context;
        private readonly IEmailService _emailService;

        public PasswordResetService(AppDbContext context, IEmailService emailService)
        {
            _context = context;
            _emailService = emailService;
        }

        public async Task<string> ForgotPasswordAsync(ForgotPasswordDto dto)
        {
            // 1. Find user by email
            var user = await _context.Users.FirstOrDefaultAsync(u => u.Email == dto.Email);
            if (user == null)
                throw new Exception("No user found with this email address.");

            // 2. Check if account is active
            if (user.AccountStatus != "active")
                throw new Exception("Your account is not active. Please contact support.");

            // 3. Generate secure reset token
            var resetToken = GenerateSecureToken();

            // 4. Store token with expiration (1 hour)
            user.PasswordResetToken = resetToken;
            user.PasswordResetTokenExpiresAt = DateTime.UtcNow.AddHours(1);
            user.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync();

            // 5. Send email with reset link
            await _emailService.SendPasswordResetEmailAsync(user.Email, resetToken);

            return "Password reset link has been sent to your email address.";
        }

        public async Task<string> ResetPasswordAsync(ResetPasswordDto dto)
        {
            // 1. Find user by token
            var user = await _context.Users
                .FirstOrDefaultAsync(u => u.PasswordResetToken == dto.Token);

            if (user == null)
                throw new Exception("Invalid or expired reset token.");

            // 2. Check if token is expired
            if (user.PasswordResetTokenExpiresAt < DateTime.UtcNow)
                throw new Exception("Reset token has expired. Please request a new one.");

            // 3. Check if account is active
            if (user.AccountStatus != "active")
                throw new Exception("Your account is not active.");

            // 4. Update password
            user.PasswordHash = BCrypt.Net.BCrypt.HashPassword(dto.NewPassword);
            
            // 5. Clear reset token
            user.PasswordResetToken = null;
            user.PasswordResetTokenExpiresAt = null;
            user.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync();

            return "Your password has been reset successfully. You can now login with your new password.";
        }



        private static string GenerateSecureToken()
        {
            // Using Guid for simplicity, but make sure it's always 32 chars
            var guid = Guid.NewGuid().ToString("N"); // ← "N" = 32 characters without dashes
            return guid;
        }


    }
}