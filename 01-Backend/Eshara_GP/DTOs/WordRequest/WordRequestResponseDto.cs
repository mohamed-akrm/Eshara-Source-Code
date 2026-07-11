namespace Eshara_GP.DTOs.WordRequest
{
    public class WordRequestResponseDto
    {
        public Guid Id { get; set; }
        public string ArabicMeaning { get; set; }
        public string VideoUrl { get; set; }
        public string? Notes { get; set; }
        public string Status { get; set; }
        public string? AdminComment { get; set; }
        public DateTime CreatedAt { get; set; }
    }
}