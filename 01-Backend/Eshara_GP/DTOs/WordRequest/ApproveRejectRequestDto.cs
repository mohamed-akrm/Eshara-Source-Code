namespace Eshara_GP.DTOs.WordRequest
{
    public class ApproveRejectRequestDto
    {
        public string? AdminComment { get; set; }
        public string? Gloss { get; set; }
        public string? Description { get; set; }
        public Guid? CategoryId { get; set; }  
    }
}