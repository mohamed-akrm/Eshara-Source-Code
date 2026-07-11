using Microsoft.AspNetCore.Http;
using System.ComponentModel.DataAnnotations;

namespace Eshara_GP.DTOs.Translation
{
    public class SignToTextRequest
    {
        [Required(ErrorMessage = "Video file is required")]
        public IFormFile VideoFile { get; set; }
    }
}