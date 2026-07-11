namespace Eshara_GP.DTOs.Translation
{
    public class AvatarResponse
    {
        public string status { get; set; }
        public string avatar_output_path { get; set; }
        public string? error { get; set; }
        public List<string>? missing_clips { get; set; }
        public List<string>? missing_tokens { get; set; }
    }
}