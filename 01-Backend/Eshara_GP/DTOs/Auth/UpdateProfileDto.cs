using System.ComponentModel.DataAnnotations;

namespace Eshara_GP.DTOs.Auth
{
    public class UpdateProfileDto
    {
        [Required]
        public string FullName { get; set; }

        [Required, EmailAddress]
        public string Email { get; set; }
    }
}