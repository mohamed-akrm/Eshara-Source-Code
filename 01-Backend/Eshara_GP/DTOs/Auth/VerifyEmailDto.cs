using System.ComponentModel.DataAnnotations;

namespace Eshara_GP.DTOs.Auth
{
    public class VerifyEmailDto
    {
        [Required, EmailAddress]
        public string Email { get; set; }

        [Required, MinLength(6), MaxLength(6)]
        public string Code { get; set; }
    }
}