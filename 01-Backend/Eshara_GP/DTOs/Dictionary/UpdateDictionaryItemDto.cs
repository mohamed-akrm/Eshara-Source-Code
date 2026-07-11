namespace Eshara_GP.DTOs.Dictionary
{
    public class UpdateDictionaryItemDto
    {
        public string? ArabicMeaning { get; set; }
        public string? Gloss { get; set; }
        public string? Description { get; set; }
        public bool IsActive { get; set; }
    }
}