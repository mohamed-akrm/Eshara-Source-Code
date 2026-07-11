namespace Eshara_GP.DTOs.Translation
{
    public class TranslationResponse
    {
        public bool success { get; set; }
        public string? message { get; set; }
        public string? videoUrl { get; set; }
        public string? text { get; set; }
        public string? jobId { get; set; }
    }
}