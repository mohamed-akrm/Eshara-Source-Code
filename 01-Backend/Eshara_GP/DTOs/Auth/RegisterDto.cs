using System.ComponentModel.DataAnnotations;

namespace Eshara_GP.DTOs.Auth
{
    public class RegisterDto
    {
        [Required, MaxLength(100)]
        public string FullName { get; set; }

        [Required, EmailAddress]
        public string Email { get; set; }

        [Required, MinLength(6)]
        public string Password { get; set; }
    }
}