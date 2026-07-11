using Microsoft.AspNetCore.Http;

namespace Eshara_GP.DTOs.Dictionary
{
    public class AddDictionaryItemDto
    {
        public string ArabicMeaning { get; set; }
        public IFormFile VideoFile { get; set; }
        public string Gloss { get; set; }
        public string? Description { get; set; }
        public string LanguageVariant { get; set; } = "EGSL-like";
        public Guid? CategoryId { get; set; }      
    }
}