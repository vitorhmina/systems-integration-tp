import { Injectable, ConflictException, NotFoundException   } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';
import { Page, pageQuery } from '../pagination';

@Injectable()
export class CountryService {
  private prisma = new PrismaClient();

  async create(data: { name: string }): Promise<any> {
    // An upsert that never updates: if the country exists it's just returned, so the migrator
    // can send the same message twice without an error or a duplicate. The other creates work
    // the same way.
    return this.prisma.country.upsert({
      where: { name: data.name },
      update: {},
      create: { name: data.name },
    });
  }
  

  async getById(id: string): Promise<any | null> {
    const country = await this.prisma.country.findUnique({
      where: { id },
    });

    if (!country) {
      throw new NotFoundException(`Country with id ${id} not found`);
    }

    return country;
  }

  async findAll(page?: string, size?: string): Promise<Page<any>> {
    const q = pageQuery(page, size);
    const [items, total] = await this.prisma.$transaction([
      // Sorted, so every page is the same each time it's asked for
      this.prisma.country.findMany({ skip: q.skip, take: q.take, orderBy: [{ name: 'asc' }, { id: 'asc' }] }),
      this.prisma.country.count(),
    ]);
    return { items, total, page: q.page, size: q.size };
  }

  async update(id: string, data: { name: string }): Promise<any> {
    const updatedCountry = await this.prisma.country.update({
      where: { id },
      data,
    });

    if (!updatedCountry) {
      throw new NotFoundException(`Country with id ${id} not found`);
    }

    return updatedCountry;
  }

  async delete(id: string): Promise<void> {
    const deletedCountry = await this.prisma.country.delete({
      where: { id },
    });

    if (!deletedCountry) {
      throw new NotFoundException(`Country with id ${id} not found`);
    }
  }
}
