using System.ComponentModel.DataAnnotations;

namespace Eshara_GP.DTOs.Translation
{
    public class TextToSignRequest
    {
        [Required(ErrorMessage = "Text is required")]
        public string Text { get; set; }
    }
}