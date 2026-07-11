using Eshara_GP.Models;

namespace Eshara_GP.Services.Interfaces
{
    public interface IJwtService
    {
        string GenerateToken(User user);
    }
}