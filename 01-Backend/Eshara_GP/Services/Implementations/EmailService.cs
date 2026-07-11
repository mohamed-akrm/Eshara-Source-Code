using MailKit.Net.Smtp;
using MimeKit;
using Eshara_GP.Services.Interfaces;

namespace Eshara_GP.Services.Implementations
{

    public class EmailService : IEmailService
    {
        private readonly IConfiguration _config;

        public EmailService(IConfiguration config)
        {
            _config = config;
        }

        // Services/EmailService.cs
        public async Task SendPasswordResetEmailAsync(string email, string token)
        {
            var resetLink = $"https://yourapp.com/reset-password?token={token}";

            var message = new MimeMessage();
            message.From.Add(new MailboxAddress("Eshara", _config["Email:From"]));
            message.To.Add(new MailboxAddress("", email));
            message.Subject = "Reset Your Eshara Password";

            message.Body = new TextPart("plain")
            {
                Text = $"Hello,\n\n" +
                       $"We received a request to reset your password for your Eshara account.\n\n" +
                       $"Click the link below to reset your password:\n" +
                       $"{resetLink}\n\n" +
                       $"This link will expire in 1 hour.\n\n" +
                       $"If you didn't request this, please ignore this email.\n\n" +
                       $"Best regards,\n" +
                       $"Eshara Team"
            };

            using var client = new SmtpClient();
            await client.ConnectAsync(_config["Email:SmtpHost"], int.Parse(_config["Email:SmtpPort"]), false);
            await client.AuthenticateAsync(_config["Email:Username"], _config["Email:Password"]);
            await client.SendAsync(message);
            await client.DisconnectAsync(true);
        }
        public async Task SendVerificationCodeAsync(string email, string code)
        {
            var message = new MimeMessage();
            message.From.Add(new MailboxAddress("Eshara", _config["Email:From"]));
            message.To.Add(new MailboxAddress("", email));
            message.Subject = "Your Eshara Verification Code";

            message.Body = new TextPart("plain")
            {
                Text = $"Your verification code is: {code}\n\nEnter this code in the app to verify your account."
            };

            using var client = new SmtpClient();
            await client.ConnectAsync(_config["Email:SmtpHost"], int.Parse(_config["Email:SmtpPort"]), false);
            await client.AuthenticateAsync(_config["Email:Username"], _config["Email:Password"]);
            await client.SendAsync(message);
            await client.DisconnectAsync(true);
        }
    }
}