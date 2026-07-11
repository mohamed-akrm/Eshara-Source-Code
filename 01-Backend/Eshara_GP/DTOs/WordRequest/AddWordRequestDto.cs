using Microsoft.AspNetCore.Http;
using System.ComponentModel.DataAnnotations;

namespace Eshara_GP.DTOs.WordRequest
{
    public class AddWordRequestDto
    {
        [Required(ErrorMessage = "Arabic meaning is required")]
        public string ArabicMeaning { get; set; }

        [Required(ErrorMessage = "Video file is required")]
        [MaxFileSize(50 * 1024 * 1024, ErrorMessage = "Video file size cannot exceed 50 MB")]
        public IFormFile VideoFile { get; set; }

        public string? Notes { get; set; }
    }


    public class MaxFileSizeAttribute : ValidationAttribute
    {
        private readonly int _maxFileSize;

        public MaxFileSizeAttribute(int maxFileSize)
        {
            _maxFileSize = maxFileSize;
        }

        protected override ValidationResult? IsValid(object? value, ValidationContext validationContext)
        {
            if (value is IFormFile file)
            {
                if (file.Length > _maxFileSize)
                {
                    return new ValidationResult($"File size cannot exceed {_maxFileSize / (1024 * 1024)} MB");
                }
            }
            return ValidationResult.Success;
        }
    }
}
