namespace Eshara_GP.DTOs.Dictionary
{
    public class DictionaryItemResponseDto
    {
        public Guid Id { get; set; }
        public string ArabicMeaning { get; set; }
        public string Gloss { get; set; }
        public string VideoUrl { get; set; }
        public string? Description { get; set; }
        public string LanguageVariant { get; set; }
        public bool IsActive { get; set; }
        public DateTime CreatedAt { get; set; }
    }
}