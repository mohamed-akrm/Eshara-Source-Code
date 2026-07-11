
#nullable disable
using System;
using System.Collections.Generic;

namespace Eshara_GP.Models;

public partial class Category
{
    public Guid Id { get; set; }

    public string Name { get; set; }

    public string Description { get; set; }

    public bool IsActive { get; set; }

    public DateTime CreatedAt { get; set; }

    public DateTime UpdatedAt { get; set; }

    public DateTime? DeletedAt { get; set; }

    public virtual ICollection<DictionaryItem> DictionaryItems { get; set; } = new List<DictionaryItem>();

    public virtual ICollection<DictionaryRequest> DictionaryRequests { get; set; } = new List<DictionaryRequest>();
}
